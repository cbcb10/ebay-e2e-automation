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

import allure
from playwright.sync_api import Page

from config.settings import Settings
from utils.models import ResultItem

DEFAULT_LIMIT: int = 5


class SearchFlow:
    """Business action: find item URLs under a price limit."""

    def __init__(self, page: Page, settings: Settings) -> None:
        """Store the page and settings, and build the page objects used by the flow."""
        raise NotImplementedError

    @allure.step("Search '{query}' with price <= {max_price} (limit {limit})")
    def search_items_by_name_under_price(self, query: str, max_price: float, limit: int = DEFAULT_LIMIT) -> list[str]:
        """Return up to ``limit`` item URLs whose displayed price is <= max_price."""
        raise NotImplementedError

    @staticmethod
    def _qualifying_items(items: list[ResultItem], max_price: float, seen_urls: set[str]) -> list[ResultItem]:
        """Filter items by price and drop URLs that were already collected."""
        raise NotImplementedError
