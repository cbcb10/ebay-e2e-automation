"""Search flow (core function #2).

Responsible for:
    search_items_by_name_under_price: search the query, apply the price
    filter when available, keep only items whose price <= max_price (as
    Money in Settings.currency, so a currency mismatch fails loudly),
    paginate with "Next" until ``limit`` URLs are collected, pages run out or
    MAX_PAGES is reached, and return up to ``limit`` unique item URLs (an
    empty list is valid).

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

from config.settings import Settings
from pages.home_page import HomePage
from pages.search_results_page import SearchResultsPage
from utils.logger import get_logger
from utils.models import CurrencyMismatchError, Money, ResultItem

DEFAULT_LIMIT: int = 5
# Safety cap: keeps live runs light if the price filter did not take effect and pages keep coming.
MAX_PAGES: int = 5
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
        collected: list[ResultItem] = []
        seen_urls: set[str] = set()
        page_number = 1
        while True:
            qualifying = self._qualifying_items(self.results_page.get_items(), budget, seen_urls)
            for item in qualifying[: limit - len(collected)]:
                collected.append(item)
                seen_urls.add(item.url)
                log.info("Collected #%d: %s | %s | %s", len(collected), item.price, item.title[:60], item.url)

            if len(collected) >= limit:
                break
            if not self.results_page.has_next_page():
                log.info("No more pages after page %d", page_number)
                break
            if page_number >= MAX_PAGES:
                log.warning("Stopping after %d pages (MAX_PAGES) with %d/%d items", page_number, len(collected), limit)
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
                    "Set EBAY_CURRENCY (or 'currency' in config.yaml) to the currency eBay displays."
                ) from error
            if within_budget:
                qualifying.append(item)
                taken_urls.add(item.url)
        return qualifying
