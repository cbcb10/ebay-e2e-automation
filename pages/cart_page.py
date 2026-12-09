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


class CartPage(BasePage):
    """The eBay shopping cart page."""

    CART_URL: str = "https://cart.ebay.com/"
    SUBTOTAL_XPATH: str = (
        "//*[@data-test-id='SUBTOTAL' or @data-test-id='ITEM_TOTAL']"
        " | //div[contains(@class,'cart-summary-line-item')][.//*[contains(text(),'Item')]]"
        "//*[contains(@class,'val-col') or contains(@class,'text-display-span')]"
    )
    CART_ITEM_SELECTOR: str = "[data-test-id='cart-bucket'] .cart-bucket-lineitem, .cart-bucket-lineitem"

    def open_cart(self) -> None:
        """Navigate to the cart page and wait until it is loaded."""
        raise NotImplementedError

    def get_subtotal(self) -> Money:
        """Read and parse the subtotal exactly as displayed on the cart page."""
        raise NotImplementedError

    def get_items_count(self) -> int:
        """Return the number of line items currently in the cart."""
        raise NotImplementedError
