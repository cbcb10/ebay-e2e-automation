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

import re

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from pages.base_page import BasePage
from utils.models import ItemUnavailableError
from utils.random_selector import pick_random

UNAVAILABLE_OPTION_PATTERN: re.Pattern[str] = re.compile(r"out of stock|unavailable|sold out", re.IGNORECASE)
PLACEHOLDER_OPTION_PATTERN: re.Pattern[str] = re.compile(r"^\s*-?\s*select\b", re.IGNORECASE)
PLACEHOLDER_OPTION_VALUE: str = "-1"


class ProductPage(BasePage):
    """A single eBay listing page."""

    TITLE_SELECTOR: str = "h1.x-item-title__mainTitle, [data-testid='x-item-title'] h1"
    ADD_TO_CART_SELECTOR: str = "#atcBtn_btn_1, [data-testid='x-atc-action'] a, [data-testid='x-atc-action'] button"
    UNAVAILABLE_MESSAGE_XPATH: str = (
        "//*[contains(text(),'This listing has ended') or contains(text(),'This listing was ended')"
        " or contains(text(),'This item is out of stock') or contains(text(),'Out of stock')]"
    )
    VARIANT_SELECT_SELECTOR: str = "select.x-msku__select-box"
    VARIANT_LISTBOX_BUTTON_SELECTOR: str = ".x-msku-evo button.listbox-button__control, [data-testid='x-msku-evo'] button.listbox-button__control"
    LISTBOX_OPTION_SELECTOR: str = "[role='option']"
    LISTBOX_CONTAINER_XPATH: str = "xpath=ancestor::*[contains(@class,'listbox-button')][1]"
    VARIANT_ERROR_XPATH: str = "//*[contains(@class,'x-msku') and contains(@class,'error')] | //*[contains(text(),'Please select')]"
    ADDED_TO_CART_JS: str = (
        "() => location.host.startsWith('cart.') || "
        "[...document.querySelectorAll('[role=dialog]')].some(d => /added to (your )?cart|in your cart/i.test(d.innerText))"
    )
    OPTIONS_JS: str = "el => [...el.options].map(o => ({value: o.value, text: o.text.trim(), disabled: o.disabled}))"

    def wait_loaded(self) -> None:
        """Run the bot-protection check and wait until the item title is visible."""
        self.check_captcha()
        self.wait_visible(self.page.locator(self.TITLE_SELECTOR).first)

    def get_title(self) -> str:
        """Return the listing title."""
        return self.page.locator(self.TITLE_SELECTOR).first.inner_text().strip()

    def is_available(self) -> bool:
        """Return True if the listing is active and has an 'Add to cart' button."""
        if self.page.locator(f"xpath={self.UNAVAILABLE_MESSAGE_XPATH}").count() > 0:
            return False
        return self.is_visible(self.page.locator(self.ADD_TO_CART_SELECTOR))

    def select_random_variants(self, seed: int | None = None) -> dict[str, str]:
        """Pick a random enabled value for every mandatory variant; return {variant: value}."""
        chosen = self._select_native_dropdowns(seed)
        chosen.update(self._select_listbox_buttons(seed))
        return chosen

    def add_to_cart(self) -> None:
        """Click 'Add to cart' and wait for the confirmation overlay or the cart page."""
        self.click(self.page.locator(self.ADD_TO_CART_SELECTOR).first)
        try:
            self.page.wait_for_function(self.ADDED_TO_CART_JS)
        except PlaywrightTimeoutError as error:
            if self.page.locator(f"xpath={self.VARIANT_ERROR_XPATH}").count() > 0:
                raise ItemUnavailableError("eBay rejected the variant selection") from error
            raise ItemUnavailableError("No 'added to cart' confirmation appeared") from error
        self.check_captcha()

    def _select_native_dropdowns(self, seed: int | None) -> dict[str, str]:
        """Handle <select>-based variant pickers."""
        chosen: dict[str, str] = {}
        for index, select in enumerate(self.page.locator(self.VARIANT_SELECT_SELECTOR).all()):
            name = select.get_attribute("aria-label") or select.get_attribute("name") or f"variant_{index}"
            options = [
                option for option in select.evaluate(self.OPTIONS_JS)
                if not option["disabled"]
                and option["value"] != PLACEHOLDER_OPTION_VALUE
                and not PLACEHOLDER_OPTION_PATTERN.match(option["text"])
                and not UNAVAILABLE_OPTION_PATTERN.search(option["text"])
            ]
            if not options:
                raise ItemUnavailableError(f"No available option for '{name}'")
            option = pick_random(options, seed)
            select.select_option(value=option["value"])
            chosen[name] = option["text"]
        return chosen

    def _select_listbox_buttons(self, seed: int | None) -> dict[str, str]:
        """Handle button/listbox-based variant pickers."""
        chosen: dict[str, str] = {}
        for index, button in enumerate(self.page.locator(self.VARIANT_LISTBOX_BUTTON_SELECTOR).all()):
            name = (button.get_attribute("aria-label") or f"variant_{index}").strip()
            self.click(button)
            container = button.locator(self.LISTBOX_CONTAINER_XPATH)
            options = container.locator(self.LISTBOX_OPTION_SELECTOR)
            self.wait_visible(options.first)
            enabled = [
                option for option in options.all()
                if option.get_attribute("aria-disabled") != "true"
                and not PLACEHOLDER_OPTION_PATTERN.match(option.inner_text())
                and not UNAVAILABLE_OPTION_PATTERN.search(option.inner_text())
            ]
            if not enabled:
                raise ItemUnavailableError(f"No available option for '{name}'")
            option = pick_random(enabled, seed)
            chosen[name] = option.inner_text().strip()
            self.click(option)
        return chosen
