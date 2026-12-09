"""Search flow (core function #2).

Responsible for:
    search_items_by_name_under_price: search the query, apply the price
    filter when available, keep only items whose price <= max_price,
    paginate with "Next" until ``limit`` URLs are collected or pages run out,
    and return up to ``limit`` unique item URLs (an empty list is valid).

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
from utils.models import ResultItem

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

        collected: list[ResultItem] = []
        seen_urls: set[str] = set()
        page_number = 1
        while True:
            qualifying = self._qualifying_items(self.results_page.get_items(), max_price, seen_urls)
            for item in qualifying[: limit - len(collected)]:
                collected.append(item)
                seen_urls.add(item.url)
                log.info("Collected #%d: %s | %s | %s", len(collected), item.price, item.title[:60], item.url)

            if len(collected) >= limit:
                break
            if not self.results_page.has_next_page():
                log.info("No more pages after page %d", page_number)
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
    def _qualifying_items(items: list[ResultItem], max_price: float, seen_urls: set[str]) -> list[ResultItem]:
        """Filter items by price and drop URLs that were already collected."""
        budget = Decimal(str(max_price))
        return [item for item in items if item.price.amount <= budget and item.url not in seen_urls]
