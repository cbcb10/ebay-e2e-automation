"""eBay Product (item) Page object.

Responsible for:
    Locators and single actions on an item page: checking availability,
    selecting random values for mandatory variants (size/color, enabled
    options only - quantity stays 1), and clicking "Add to cart" (accepting
    either the confirmation overlay or a redirect to the cart).

Must NOT:
    Loop over items, manage tabs, decide to skip items, or assert.

Uses layers:
    pages.base_page (BasePage); utils.random_selector; utils.models.
"""
from __future__ import annotations

from pages.base_page import BasePage


class ProductPage(BasePage):
    """A single eBay listing page."""

    ADD_TO_CART_SELECTOR: str = "#atcBtn_btn_1, [data-testid='x-atc-action'] a, [data-testid='x-atc-action'] button"
    UNAVAILABLE_MESSAGE_XPATH: str = (
        "//*[contains(text(),'This listing has ended') or contains(text(),'Out of stock')"
        " or contains(text(),'This listing was ended')]"
    )
    VARIANT_SELECT_SELECTOR: str = "select[id^='x-msku__select-box'], select.x-msku__select-box"
    VARIANT_LISTBOX_BUTTON_SELECTOR: str = "[data-testid='x-msku-evo'] button.listbox-button__control"
    ENABLED_LISTBOX_OPTION_SELECTOR: str = "[role='option']:not([aria-disabled='true'])"
    ADDED_TO_CART_DIALOG_SELECTOR: str = "[role='dialog'][aria-label*='cart' i], .clp-atc-dialog"
    PLACEHOLDER_OPTION_TEXT: str = "Select"

    def wait_loaded(self) -> None:
        """Wait until the item title is visible."""
        raise NotImplementedError

    def is_available(self) -> bool:
        """Return True if the listing is active and has an 'Add to cart' button."""
        raise NotImplementedError

    def select_random_variants(self, seed: int | None = None) -> dict[str, str]:
        """Pick a random enabled value for every mandatory variant; return {variant: value}."""
        raise NotImplementedError

    def add_to_cart(self) -> None:
        """Click 'Add to cart' and wait for the confirmation overlay or the cart page."""
        raise NotImplementedError

    def _select_native_dropdowns(self, seed: int | None) -> dict[str, str]:
        """Handle <select>-based variant pickers."""
        raise NotImplementedError

    def _select_listbox_buttons(self, seed: int | None) -> dict[str, str]:
        """Handle button/listbox-based variant pickers."""
        raise NotImplementedError
