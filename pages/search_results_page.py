"""eBay Search Results Page object.

Responsible for:
    Locators and single actions on the results page: applying the min/max
    price filter, extracting result cards with XPath (url + title + parsed
    price, skipping ghost/placeholder cards), and pagination (has next /
    go next).

Must NOT:
    Decide which items qualify (<= max price), how many to collect, or when
    to stop paginating - that is flow logic. No assertions.

Uses layers:
    pages.base_page (BasePage); utils.price_parser; utils.models (ResultItem).
"""
from __future__ import annotations

from pages.base_page import BasePage
from utils.models import ResultItem


class SearchResultsPage(BasePage):
    """The eBay search results listing (one page of results at a time)."""

    # XPath (assignment requirement) - covers both known card layouts (s-item / s-card).
    RESULT_CARDS_XPATH: str = (
        "//ul[contains(@class,'srp-results')]"
        "/li[contains(@class,'s-item') or contains(@class,'s-card')]"
    )
    CARD_LINK_XPATH: str = ".//a[contains(@href,'/itm/')]"
    CARD_TITLE_XPATH: str = ".//*[contains(@class,'s-item__title') or contains(@class,'s-card__title')]"
    CARD_PRICE_XPATH: str = ".//*[contains(@class,'s-item__price') or contains(@class,'s-card__price')]"
    MIN_PRICE_INPUT_SELECTOR: str = "input[aria-label*='Minimum Value']"
    MAX_PRICE_INPUT_SELECTOR: str = "input[aria-label*='Maximum Value']"
    PRICE_SUBMIT_SELECTOR: str = "button[aria-label*='Submit price range']"
    NEXT_PAGE_SELECTOR: str = "a.pagination__next"
    MAX_PRICE_URL_PARAM: str = "_udhi"
    MIN_PRICE_URL_PARAM: str = "_udlo"

    def wait_loaded(self) -> None:
        """Wait until the results list (or the 'no results' message) is visible."""
        raise NotImplementedError

    def has_price_filter(self) -> bool:
        """Return True if the min/max price inputs are present on the page."""
        raise NotImplementedError

    def apply_price_filter(self, min_price: float | None, max_price: float | None) -> None:
        """Fill the price inputs and submit; fall back to URL params if the UI filter is absent."""
        raise NotImplementedError

    def get_items(self) -> list[ResultItem]:
        """Return every valid result card on the current page (via XPath)."""
        raise NotImplementedError

    def has_next_page(self) -> bool:
        """Return True if an enabled 'Next' pagination link exists."""
        raise NotImplementedError

    def go_to_next_page(self) -> None:
        """Click 'Next' and wait for the new results page to load."""
        raise NotImplementedError

    @staticmethod
    def _normalize_item_url(href: str) -> str:
        """Strip tracking params and return a canonical https://www.ebay.com/itm/<id> URL."""
        raise NotImplementedError
