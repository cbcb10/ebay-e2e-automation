"""eBay Cart Page object.

Responsible for:
    Locators and single actions on the shopping cart: opening it, reading
    the displayed items subtotal as Money, and counting cart line items.

Must NOT:
    Compute budgets/thresholds or assert - that is flow logic.

Uses layers:
    pages.base_page (BasePage); utils.price_parser; utils.models (Money).
"""
from __future__ import annotations

from pages.base_page import BasePage
from utils.models import Money
from utils.price_parser import parse_price


class CartPage(BasePage):
    """The eBay shopping cart page."""

    CART_URL: str = "https://cart.ebay.com/"
    SUBTOTAL_SELECTOR: str = "[data-test-id='SUBTOTAL']"
    SUBTOTAL_FALLBACK_XPATH: str = (
        "//*[contains(@class,'cart-summary')]//*[normalize-space(text())='Subtotal']"
        "/ancestor::*[contains(@class,'line-item') or self::tr or self::dl][1]"
    )
    CART_ITEM_SELECTOR: str = "[data-test-id='cart-bucket'] .cart-bucket-lineitem, .cart-bucket-lineitem"
    EMPTY_CART_XPATH: str = "//*[contains(text(),\"You don't have any items in your cart\")]"
    CART_READY_SELECTOR: str = "[data-test-id='SUBTOTAL'], .cart-summary, .empty-cart"

    def open_cart(self) -> None:
        """Navigate to the cart page and wait until the summary or the empty-cart message is shown."""
        self.open(self.CART_URL)
        self.wait_visible(
            self.page.locator(self.CART_READY_SELECTOR).or_(self.page.locator(f"xpath={self.EMPTY_CART_XPATH}")).first
        )

    def is_empty(self) -> bool:
        """Return True if the cart shows its empty-state message."""
        return self.page.locator(f"xpath={self.EMPTY_CART_XPATH}").count() > 0

    def get_subtotal(self) -> Money:
        """Read and parse the subtotal exactly as displayed on the cart page."""
        subtotal = self.page.locator(self.SUBTOTAL_SELECTOR)
        if subtotal.count() == 0:
            subtotal = self.page.locator(f"xpath={self.SUBTOTAL_FALLBACK_XPATH}")
        text = self.wait_visible(subtotal.first).inner_text()
        self.log.info("Cart subtotal text: %r", text)
        return parse_price(text)

    def get_items_count(self) -> int:
        """Return the number of line items currently in the cart."""
        return self.page.locator(self.CART_ITEM_SELECTOR).count()
