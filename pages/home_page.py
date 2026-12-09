"""eBay Home Page object.

Responsible for:
    Locators and single actions of the eBay home page: opening it and
    submitting a search query.

Must NOT:
    Read search results, decide business logic, or assert.

Uses layers:
    pages.base_page (BasePage).
"""
from __future__ import annotations

from pages.base_page import BasePage


class HomePage(BasePage):
    """The eBay landing page (search box)."""

    SEARCH_INPUT_SELECTOR: str = "input#gh-ac"
    SEARCH_BUTTON_SELECTOR: str = "#gh-search-btn, #gh-btn"

    def open_home(self) -> None:
        """Navigate to the eBay home page."""
        raise NotImplementedError

    def search(self, query: str) -> None:
        """Type the query into the search box and submit it."""
        raise NotImplementedError
