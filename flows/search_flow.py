"""Search flow (core function #2).

Responsible for:
    search_items_by_name_under_price: search the query, apply the price
    filter when available, keep only items whose price <= max_price (as
    Money in Settings.currency, so a currency mismatch fails loudly),
    paginate with "Next" and return up to ``limit`` unique item URLs (an
    empty list is valid). Paging stops when:
      * ``limit`` URLs are collected, or there is no enabled "Next" page
        (the assignment's rule);
      * loop guard: the next page URL was already visited, the page just
        opened was already visited, or a page shows no item URL that was not
        already seen on an earlier page (a page whose new items are all over
        budget is normal and does NOT stop paging);
      * optional cap: Settings.max_search_pages pages were read (default None
        = no cap). The loop guard and the cap log a warning, since the result
        may be partial.

Must NOT:
    Hold raw locators or talk to Playwright directly beyond passing the page
    to page objects. No assertions.

Uses layers:
    pages (HomePage, SearchResultsPage); utils (logger, models); config.Settings.
"""
from __future__ import annotations

from decimal import Decimal

import allure
from playwright.sync_api import Page

from config.settings import CURRENCY_MISMATCH_HINT, Settings
from pages.home_page import HomePage
from pages.search_results_page import SearchResultsPage
from utils.logger import get_logger
from utils.models import CurrencyMismatchError, Money, ResultItem

DEFAULT_LIMIT: int = 5
log = get_logger("SearchFlow")


class SearchFlow:
    """Business action: find item URLs under a price limit."""

    def __init__(self, page: Page, settings: Settings) -> None:
        """Store the page and settings, and build the page objects used by the flow."""
        self.page = page
        self.settings = settings
        self.home_page = HomePage(page, settings)
        self.results_page = SearchResultsPage(page, settings)

    @allure.step("Search '{query}' with price <= {max_price} (limit {limit})")
    def search_items_by_name_under_price(self, query: str, max_price: float, limit: int = DEFAULT_LIMIT) -> list[str]:
        """Return up to ``limit`` item URLs whose displayed price is <= max_price."""
        self.home_page.open_home()
        self.home_page.search(query)
        self.results_page.wait_loaded()
        self.results_page.apply_price_filter(min_price=None, max_price=max_price)

        budget = Money(Decimal(str(max_price)), self.settings.currency)
        max_pages = self.settings.max_search_pages
        collected: list[ResultItem] = []
        collected_urls: set[str] = set()
        seen_item_urls: set[str] = set()
        visited_page_urls: set[str] = set()
        page_number = 1
        while True:
            page_url = self.results_page.current_url()
            if page_url in visited_page_urls:
                log.warning("Stopping: page %d (%s) was already visited (repeated page), returning %d/%d items; "
                            "the result may be partial", page_number, page_url, len(collected), limit)
                break
            visited_page_urls.add(page_url)

            items = self.results_page.get_items()
            new_item_urls = {item.url for item in items} - seen_item_urls
            seen_item_urls.update(new_item_urls)
            for item in self._qualifying_items(items, budget, collected_urls)[: limit - len(collected)]:
                collected.append(item)
                collected_urls.add(item.url)
                log.info("Collected #%d: %s | %s | %s", len(collected), item.price, item.title[:60], item.url)

            if len(collected) >= limit:
                break
            next_url = self.results_page.next_page_url()
            if next_url is None:
                log.info("No more pages after page %d", page_number)
                break
            if not new_item_urls:
                log.warning("Stopping: page %d shows no item URL that was not already seen (repeated or empty "
                            "results), returning %d/%d items; the result may be partial",
                            page_number, len(collected), limit)
                break
            if next_url in visited_page_urls:
                log.warning("Stopping: 'Next' on page %d points to an already visited page (%s), returning %d/%d "
                            "items; the result may be partial", page_number, next_url, len(collected), limit)
                break
            if max_pages is not None and page_number >= max_pages:
                log.warning("Stopping after %d pages (max_search_pages cap) with %d/%d items; more pages exist, "
                            "so the result may be partial", page_number, len(collected), limit)
                break
            page_number += 1
            log.info("Only %d/%d items so far, moving to page %d", len(collected), limit, page_number)
            self.results_page.go_to_next_page()

        urls = [item.url for item in collected]
        allure.attach("\n".join(f"{i.price} | {i.title} | {i.url}" for i in collected) or "(none)",
                      name="collected_items", attachment_type=allure.attachment_type.TEXT)
        log.info("Search '%s' <= %s returned %d/%d items", query, max_price, len(urls), limit)
        return urls

    @staticmethod
    def _qualifying_items(items: list[ResultItem], budget: Money, seen_urls: set[str]) -> list[ResultItem]:
        """Return the not-yet-collected items priced <= budget, each URL at most once.

        eBay can list the same item twice on one page, so duplicates within ``items`` are dropped too
        (``seen_urls`` itself is not modified). Prices are compared as Money, so an item shown in
        another currency than the budget raises CurrencyMismatchError instead of being compared by
        its bare number.
        """
        qualifying: list[ResultItem] = []
        taken_urls = set(seen_urls)
        for item in items:
            if item.url in taken_urls:
                continue
            try:
                within_budget = item.price <= budget
            except CurrencyMismatchError as error:
                raise CurrencyMismatchError(
                    f"{item.url} is priced in {item.price.currency}, the budget is in {budget.currency}. "
                    f"{CURRENCY_MISMATCH_HINT}"
                ) from error
            if within_budget:
                qualifying.append(item)
                taken_urls.add(item.url)
        return qualifying
