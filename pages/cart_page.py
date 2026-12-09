"""eBay Cart Page object.

Responsible for:
    Locators and single actions on the shopping cart: opening it, reading
    the displayed items subtotal as Money, counting cart line items, and
    removing all items (used as a test precondition when the cart is shared).

Must NOT:
    Compute budgets/thresholds or assert - that is flow logic.

Uses layers:
    pages.base_page (BasePage); utils.price_parser; utils.models (Money).
"""
from __future__ import annotations

import re

from playwright.sync_api import Locator

from pages.base_page import VISIBLE_ELEMENT_XPATH, BasePage
from utils.models import Money
from utils.price_parser import parse_price

HAS_DIGIT_PATTERN: re.Pattern[str] = re.compile(r"\d")


class CartPage(BasePage):
    """The eBay shopping cart page."""

    CART_URL: str = "https://cart.ebay.com/"
    # The summary values are rendered client-side; the element exists empty before that.
    SUBTOTAL_SELECTOR: str = "[data-test-id='SUBTOTAL']"
    CART_ITEM_SELECTOR: str = "[data-test-id='cart-item-link']"
    REMOVE_ITEM_SELECTOR: str = "[data-test-id='cart-remove-item']"
    EMPTY_CART_XPATH: str = f"{VISIBLE_ELEMENT_XPATH}[contains(text(),\"You don't have any items in your cart\")]"

    def open_cart(self) -> None:
        """Navigate to the cart page and wait until a filled subtotal or the empty-cart message is shown."""
        self.open(self.CART_URL)
        self.wait_visible(self._filled_subtotal().or_(self.page.locator(f"xpath={self.EMPTY_CART_XPATH}")).first)

    def is_empty(self) -> bool:
        """Return True if the cart shows its empty-state message."""
        return self.page.locator(f"xpath={self.EMPTY_CART_XPATH}").count() > 0

    def get_subtotal(self) -> Money:
        """Read and parse the subtotal exactly as displayed on the cart page."""
        text = self.wait_visible(self._filled_subtotal().first).inner_text()
        self.log.info("Cart subtotal text: %r", text)
        return parse_price(text)

    def get_items_count(self) -> int:
        """Return the number of line items currently in the cart."""
        return self.page.locator(self.CART_ITEM_SELECTOR).count()

    def remove_all_items(self) -> int:
        """Remove every line item (one at a time, waiting for each removal); return how many were removed."""
        initial_count = self.get_items_count()
        for expected_remaining in range(initial_count - 1, -1, -1):
            self.click(self.page.locator(self.REMOVE_ITEM_SELECTOR).first)
            self.page.wait_for_function(
                "([sel, n]) => document.querySelectorAll(sel).length <= n",
                arg=[self.CART_ITEM_SELECTOR, expected_remaining],
            )
        return initial_count

    def _filled_subtotal(self) -> Locator:
        """Locator of the subtotal element once it contains a number."""
        return self.page.locator(self.SUBTOTAL_SELECTOR).filter(has_text=HAS_DIGIT_PATTERN)
