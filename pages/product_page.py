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

from playwright.sync_api import Locator
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from pages.base_page import VISIBLE_ELEMENT_XPATH, BasePage
from utils.models import ItemUnavailableError
from utils.random_selector import pick_random

UNAVAILABLE_OPTION_PATTERN: re.Pattern[str] = re.compile(r"out of stock|unavailable|sold out", re.IGNORECASE)
PLACEHOLDER_OPTION_PATTERN: re.Pattern[str] = re.compile(r"^\s*-?\s*select\b", re.IGNORECASE)
SELECTED_SUFFIX_PATTERN: re.Pattern[str] = re.compile(r"\s*selected\s*$", re.IGNORECASE)
PLACEHOLDER_OPTION_VALUE: str = "-1"


class ProductPage(BasePage):
    """A single eBay listing page."""

    TITLE_SELECTOR: str = "h1.x-item-title__mainTitle, [data-testid='x-item-title'] h1"
    ADD_TO_CART_SELECTOR: str = "#atcBtn_btn_1, [data-testid='x-atc-action'] a[data-testid='ux-call-to-action']"
    # Listing-level messages only: variant-level "Out of stock" (one size) must not mark the whole item unavailable.
    UNAVAILABLE_MESSAGE_XPATH: str = (
        f"{VISIBLE_ELEMENT_XPATH}[contains(text(),'This listing has ended') or contains(text(),'This listing was ended')"
        " or contains(text(),'This item is out of stock') or contains(text(),'is no longer available')]"
    )
    VARIANT_SELECT_SELECTOR: str = "select.x-msku__select-box"
    VARIANT_LISTBOX_BUTTON_SELECTOR: str = "[data-testid='x-msku-evo'] button.listbox-button__control"
    LISTBOX_CONTAINER_XPATH: str = "xpath=ancestor::*[contains(concat(' ', @class, ' '), ' listbox-button ')][1]"
    LISTBOX_OPTION_SELECTOR: str = "[role='option']"
    EXPANDED_ATTRIBUTE: str = "aria-expanded"
    COLLAPSED_SELECTOR: str = "[aria-expanded='false']"
    VARIANT_ERROR_XPATH: str = (
        f"{VISIBLE_ELEMENT_XPATH}[contains(@class,'x-msku') and contains(@class,'error')]"
        f" | {VISIBLE_ELEMENT_XPATH}[contains(text(),'Please select')]"
    )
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
        """Return True if the listing is active and has an 'Add to cart' button.

        Waits (default timeout) for either the button or an 'ended / out of stock' message, so a
        slow-loading page is not mistaken for an unavailable one.
        """
        add_to_cart = self.page.locator(self.ADD_TO_CART_SELECTOR)
        unavailable = self.page.locator(f"xpath={self.UNAVAILABLE_MESSAGE_XPATH}")
        try:
            add_to_cart.or_(unavailable).first.wait_for(state="visible")
        except PlaywrightTimeoutError:
            return False
        return unavailable.count() == 0 and add_to_cart.first.is_visible()

    def select_random_variants(self, seed: int | None = None) -> dict[str, str]:
        """Pick a random enabled value for every mandatory variant; return {variant: value}."""
        chosen = self._select_native_dropdowns(seed)
        chosen.update(self._select_listbox_buttons(seed))
        return chosen

    def add_to_cart(self) -> None:
        """Click 'Add to cart' and wait for the confirmation overlay or the cart page.

        The click does not wait for navigations itself (eBay schedules unrelated background navigations
        that can stall it); the explicit wait below is the real success condition.
        """
        self.click(self.page.locator(self.ADD_TO_CART_SELECTOR).first, expect_navigation=False)
        try:
            self.page.wait_for_function(self.ADDED_TO_CART_JS)
        except PlaywrightTimeoutError as error:
            if self.page.locator(f"xpath={self.VARIANT_ERROR_XPATH}").count() > 0:
                raise ItemUnavailableError("eBay rejected the variant selection") from error
            raise ItemUnavailableError("No 'added to cart' confirmation appeared") from error
        self.check_captcha()

    def _select_native_dropdowns(self, seed: int | None) -> dict[str, str]:
        """Handle <select>-based variant pickers (older item page layout)."""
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
        """Handle button/listbox-based variant pickers (current item page layout)."""
        chosen: dict[str, str] = {}
        for index, button in enumerate(self.page.locator(self.VARIANT_LISTBOX_BUTTON_SELECTOR).all()):
            name = button.locator(".btn__label").first.inner_text().strip(" :") if button.locator(
                ".btn__label").count() else f"variant_{index}"
            self.click(button, expect_navigation=False)
            options = button.locator(self.LISTBOX_CONTAINER_XPATH).locator(self.LISTBOX_OPTION_SELECTOR)
            # Long lists scroll inside their own panel and the "Select" placeholder may be hidden,
            # so wait for any visible option rather than the first one.
            self.wait_visible(options.filter(visible=True).first)
            enabled = [option for option in options.all() if self._is_selectable(option)]
            if not enabled:
                raise ItemUnavailableError(f"No available option for '{name}'")
            option = pick_random(enabled, seed)
            chosen[name] = SELECTED_SUFFIX_PATTERN.sub("", option.inner_text().strip())
            self.click(option, expect_navigation=False)
            self._close_listbox(button)
            # Some variant pickers trigger a full page refresh after a choice.
            self.page.wait_for_load_state("domcontentloaded")
        return chosen

    def _close_listbox(self, button: Locator) -> None:
        """Close the dropdown if it stayed open (eBay keeps it open when the already-selected value is chosen)."""
        if button.get_attribute(self.EXPANDED_ATTRIBUTE) == "true":
            self.page.keyboard.press("Escape")
        button.and_(self.page.locator(self.COLLAPSED_SELECTOR)).wait_for(state="visible")

    @staticmethod
    def _is_selectable(option: Locator) -> bool:
        """Return True for an enabled, in-stock, non-placeholder listbox option."""
        text = option.inner_text()
        disabled = option.get_attribute("aria-disabled") == "true" or "disabled" in (option.get_attribute("class") or "")
        return not disabled and not PLACEHOLDER_OPTION_PATTERN.match(text) and not UNAVAILABLE_OPTION_PATTERN.search(text)
