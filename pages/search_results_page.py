"""eBay Search Results Page object.

Responsible for:
    Locators and single actions on the results page: applying the min/max
    price filter, extracting result cards with XPath (url + title + parsed
    price, skipping ghost/placeholder cards and the "fewer words" section),
    and pagination (has next / next URL / go next, with page URLs normalized
    so the flow can recognize a repeated page).

Must NOT:
    Decide which items qualify (<= max price), how many to collect, or when
    to stop paginating - that is flow logic. No assertions.

Uses layers:
    pages.base_page (BasePage); utils.price_parser; utils.models (ResultItem).
"""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

from pages.base_page import BasePage
from utils.models import PriceParseError, ResultItem
from utils.price_parser import parse_price

ITEM_ID_PATTERN: re.Pattern[str] = re.compile(r"/itm/(?:[^/?#]+/)?(\d{6,})")
GHOST_ITEM_ID: str = "123456"
GHOST_TITLE: str = "Shop on eBay"
# Query params that track the click (where it came from, campaign, session) and do not change which results
# are shown. Dropped before page URLs are compared; anything not listed here is kept, so two different result
# pages are never mistaken for the same one.
TRACKING_URL_PARAMS: frozenset[str] = frozenset({
    "_trksid", "_trkparms", "_from", "rt", "_odkw", "_osacat",
    "mkcid", "mkrid", "mkevt", "campid", "toolid", "customid", "hash", "amdata", "itmmeta",
})


class SearchResultsPage(BasePage):
    """The eBay search results listing (one page of results at a time)."""

    # XPath (assignment requirement). Covers both card layouts (s-item / s-card) and
    # stops before eBay's "Results matching fewer words" section (less relevant results).
    RESULT_CARDS_XPATH: str = (
        "//ul[contains(@class,'srp-results')]"
        "/li[contains(@class,'s-item') or contains(@class,'s-card')]"
        "[not(preceding-sibling::li[contains(@class,'srp-river-answer--REWRITE_START')])]"
    )
    CARD_LINK_XPATH: str = ".//a[contains(@href,'/itm/')]"
    CARD_TITLE_XPATH: str = (
        ".//*[contains(@class,'s-item__title') or contains(@class,'s-card__title')]"
    )
    # A range is split into several price elements ("ILS 10.00", " to ", "ILS 20.00"), so all are read.
    # Previous ("was") prices carry a 'strikethrough' class and no '__price' class, so they never match.
    CARD_PRICE_XPATH: str = (
        ".//*[(contains(@class,'s-item__price') or contains(@class,'s-card__price'))"
        " and not(contains(@class,'strikethrough'))]"
    )
    TITLE_HIDDEN_SUFFIX: str = "Opens in a new window or tab"
    # Evaluates the relative XPaths inside each card (document.evaluate) and returns raw strings.
    EXTRACT_CARDS_JS: str = """(cards, [linkXp, titleXp, priceXp]) => cards.map(card => {
        const nodes = xp => {
            const r = document.evaluate(xp, card, null, XPathResult.ORDERED_NODE_SNAPSHOT_TYPE, null);
            return Array.from({length: r.snapshotLength}, (_, i) => r.snapshotItem(i));
        };
        const link = nodes(linkXp)[0], title = nodes(titleXp)[0];
        return {
            href: link ? link.getAttribute('href') : null,
            title: title ? title.textContent : '',
            prices: nodes(priceXp).map(e => e.textContent.trim()),
        };
    })"""
    RESULTS_LIST_SELECTOR: str = "ul.srp-results"
    NO_RESULTS_SELECTOR: str = ".srp-save-null-search, .srp-controls__count-heading:has-text('0 results')"
    MIN_PRICE_INPUT_SELECTOR: str = "input[aria-label^='Minimum Value']"
    MAX_PRICE_INPUT_SELECTOR: str = "input[aria-label^='Maximum Value']"
    PRICE_SUBMIT_SELECTOR: str = "button[title='Submit price range']"
    NEXT_PAGE_SELECTOR: str = "a.pagination__next"
    MAX_PRICE_URL_PARAM: str = "_udhi"
    MIN_PRICE_URL_PARAM: str = "_udlo"
    ITEM_URL_TEMPLATE: str = "{base_url}/itm/{item_id}"

    def wait_loaded(self) -> None:
        """Run the bot-protection check, then wait for the results list or the 'no results' message."""
        self.check_captcha()
        self.wait_visible(
            self.page.locator(self.RESULTS_LIST_SELECTOR).or_(self.page.locator(self.NO_RESULTS_SELECTOR)).first
        )

    def has_price_filter(self) -> bool:
        """Return True if the max price input is present and visible on the page."""
        return self.is_visible(self.page.locator(self.MAX_PRICE_INPUT_SELECTOR))

    def apply_price_filter(self, min_price: float | None, max_price: float | None) -> None:
        """Fill the price inputs and submit; fall back to URL params if the UI filter is absent."""
        if self.has_price_filter():
            self.log.info("Applying price filter via UI: min=%s max=%s", min_price, max_price)
            if min_price is not None:
                self.fill(self.page.locator(self.MIN_PRICE_INPUT_SELECTOR).first, self._format_price(min_price))
            if max_price is not None:
                self.fill(self.page.locator(self.MAX_PRICE_INPUT_SELECTOR).first, self._format_price(max_price))
            self.click(self.page.locator(self.PRICE_SUBMIT_SELECTOR).first)
            self.page.wait_for_url(re.compile(rf"[?&]({self.MAX_PRICE_URL_PARAM}|{self.MIN_PRICE_URL_PARAM})="))
        else:
            self.log.info("No UI price filter found, using URL params: min=%s max=%s", min_price, max_price)
            self.open(self._url_with_price_params(self.page.url, min_price, max_price))
        self.wait_loaded()

    def get_items(self) -> list[ResultItem]:
        """Return every valid result card on the current page.

        Cards are located with RESULT_CARDS_XPATH; link/title/price are read with the relative
        XPaths below, evaluated in the browser in a single round trip (fast over CDP too).
        """
        raw_cards: list[dict[str, Any]] = self.page.locator(f"xpath={self.RESULT_CARDS_XPATH}").evaluate_all(
            self.EXTRACT_CARDS_JS, [self.CARD_LINK_XPATH, self.CARD_TITLE_XPATH, self.CARD_PRICE_XPATH]
        )
        items = [item for item in (self._to_result_item(raw) for raw in raw_cards) if item]
        self.log.info("Found %d valid result cards (of %d) on %s", len(items), len(raw_cards), self.page.url)
        return items

    def has_next_page(self) -> bool:
        """Return True if an enabled 'Next' pagination link exists."""
        next_link = self.page.locator(self.NEXT_PAGE_SELECTOR)
        if next_link.count() == 0:
            return False
        first = next_link.first
        return first.get_attribute("aria-disabled") != "true" and bool(first.get_attribute("href"))

    def current_url(self) -> str:
        """Return the current results page URL, normalized for comparison (see normalize_page_url)."""
        return self.normalize_page_url(self.page.url)

    def next_page_url(self) -> str | None:
        """Return the normalized URL the enabled 'Next' link points to, or None if there is no next page."""
        if not self.has_next_page():
            return None
        href = self.page.locator(self.NEXT_PAGE_SELECTOR).first.get_attribute("href") or ""
        return self.normalize_page_url(urljoin(self.page.url, href))

    @staticmethod
    def normalize_page_url(url: str) -> str:
        """Return ``url`` without tracking params or fragment, with lower-case host and sorted params.

        Used only to compare result pages; navigation always uses the link as eBay rendered it.
        """
        parts = urlparse(url)
        query = sorted((key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
                       if key.lower() not in TRACKING_URL_PARAMS)
        return urlunparse(parts._replace(scheme=parts.scheme.lower(), netloc=parts.netloc.lower(),
                                         query=urlencode(query), fragment=""))

    def go_to_next_page(self) -> None:
        """Navigate to the 'Next' page URL and wait for the new results page to load."""
        next_url = self.page.locator(self.NEXT_PAGE_SELECTOR).first.get_attribute("href")
        if not next_url:
            raise RuntimeError("'Next' link has no href")
        self.open(next_url)
        self.wait_loaded()

    def _to_result_item(self, raw: dict[str, Any]) -> ResultItem | None:
        """Build a ResultItem from one extracted card, or return None for ghost / incomplete cards."""
        url = self._normalize_item_url(raw.get("href") or "")
        title = (raw.get("title") or "").replace(self.TITLE_HIDDEN_SUFFIX, "").strip()
        prices: list[str] = raw.get("prices") or []
        if not url or not prices or GHOST_TITLE in title:
            return None
        try:
            return ResultItem(url=url, title=title, price=parse_price(" ".join(prices)))
        except PriceParseError as error:
            self.log.debug("Skipping card with unparsable price (%s): %s", error, url)
            return None

    def _normalize_item_url(self, href: str) -> str:
        """Strip tracking params and return a canonical <base_url>/itm/<id> URL ('' for ghost cards)."""
        match = ITEM_ID_PATTERN.search(href)
        if not match or match.group(1) == GHOST_ITEM_ID:
            return ""
        return self.ITEM_URL_TEMPLATE.format(base_url=self.settings.base_url, item_id=match.group(1))

    def _url_with_price_params(self, url: str, min_price: float | None, max_price: float | None) -> str:
        """Return the current URL with _udlo/_udhi price params set."""
        parts = urlparse(url)
        query = dict(parse_qsl(parts.query))
        if min_price is not None:
            query[self.MIN_PRICE_URL_PARAM] = self._format_price(min_price)
        if max_price is not None:
            query[self.MAX_PRICE_URL_PARAM] = self._format_price(max_price)
        return urlunparse(parts._replace(query=urlencode(query)))

    @staticmethod
    def _format_price(value: float) -> str:
        """Format a price for eBay inputs (no trailing '.0' for whole numbers)."""
        return f"{value:g}"
