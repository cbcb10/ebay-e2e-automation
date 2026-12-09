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

    HOME_PATH: str = "/"
    SEARCH_INPUT_SELECTOR: str = "input#gh-ac"
    SEARCH_BUTTON_SELECTOR: str = "button#gh-search-btn"
    SEARCH_RESULTS_URL_GLOB: str = "**/sch/**"

    def open_home(self) -> None:
        """Navigate to the eBay home page and wait for the search box."""
        self.open(self.HOME_PATH)
        self.wait_visible(self.page.locator(self.SEARCH_INPUT_SELECTOR))

    def search(self, query: str) -> None:
        """Type the query into the search box, submit it and wait for the results URL."""
        self.fill(self.page.locator(self.SEARCH_INPUT_SELECTOR), query)
        self.click(self.page.locator(self.SEARCH_BUTTON_SELECTOR))
        self.page.wait_for_url(self.SEARCH_RESULTS_URL_GLOB, wait_until="domcontentloaded")
        self.check_captcha()
