"""eBay Product (item) Page object.

Responsible for:
    Locators and single actions on an item page: checking availability,
    listing the AVAILABLE values of every variant picker (size/color;
    quantity stays 1) and selecting the value the caller chose, and clicking
    "Add to cart" (accepting either the confirmation overlay or a redirect
    to the cart).

Must NOT:
    Decide WHICH variant value to take (the flow passes a chooser, e.g. a
    random pick), loop over items, manage tabs, decide to skip items, or
    assert.

Uses layers:
    pages.base_page (BasePage); utils.models.
"""
from __future__ import annotations

import re
from collections.abc import Callable

from playwright.sync_api import Locator
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from pages.base_page import VISIBLE_ELEMENT_XPATH, BasePage
from utils.models import ItemUnavailableError

UNAVAILABLE_OPTION_PATTERN: re.Pattern[str] = re.compile(r"out of stock|unavailable|sold out", re.IGNORECASE)
PLACEHOLDER_OPTION_PATTERN: re.Pattern[str] = re.compile(r"^\s*-?\s*select\b", re.IGNORECASE)
SELECTED_SUFFIX_PATTERN: re.Pattern[str] = re.compile(r"\s*selected\s*$", re.IGNORECASE)
PLACEHOLDER_OPTION_VALUE: str = "-1"

# Called with (variant name, texts of its available options); returns the text to select.
VariantChooser = Callable[[str, list[str]], str]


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
    VARIANT_LABEL_SELECTOR: str = ".btn__label"
    VARIANT_LABEL_TRIM_CHARS: str = " :"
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

    def select_variants(self, choose: VariantChooser) -> dict[str, str]:
        """Select a value for every variant picker; ``choose`` decides among the available values.

        Raises ItemUnavailableError if a picker has no available value. Returns {variant: value}.
        """
        chosen = self._select_native_dropdowns(choose)
        chosen.update(self._select_listbox_buttons(choose))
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

    def _select_native_dropdowns(self, choose: VariantChooser) -> dict[str, str]:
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
            texts = [option["text"] for option in options]
            option = options[texts.index(choose(name, texts))]
            select.select_option(value=option["value"])
            chosen[name] = option["text"]
        return chosen

    def _select_listbox_buttons(self, choose: VariantChooser) -> dict[str, str]:
        """Handle button/listbox-based variant pickers (current item page layout)."""
        chosen: dict[str, str] = {}
        for index, button in enumerate(self.page.locator(self.VARIANT_LISTBOX_BUTTON_SELECTOR).all()):
            name = self._variant_name(button, index)
            self.click(button, expect_navigation=False)
            options = button.locator(self.LISTBOX_CONTAINER_XPATH).locator(self.LISTBOX_OPTION_SELECTOR)
            # Long lists scroll inside their own panel and the "Select" placeholder may be hidden,
            # so wait for any visible option rather than the first one.
            self.wait_visible(options.filter(visible=True).first)
            # Only visible options can be clicked: eBay keeps hidden option nodes in some listboxes.
            candidates = [(option, option.inner_text()) for option in options.filter(visible=True).all()]
            enabled = [(option, text) for option, text in candidates if self._is_selectable(option, text)]
            if not enabled:
                raise ItemUnavailableError(f"No available option for '{name}'")
            texts = [SELECTED_SUFFIX_PATTERN.sub("", text.strip()) for _, text in enabled]
            choice = choose(name, texts)
            self.click(enabled[texts.index(choice)][0], expect_navigation=False)
            chosen[name] = choice
            self._close_listbox(button)
            # Some variant pickers trigger a full page refresh after a choice.
            self.page.wait_for_load_state("domcontentloaded")
        return chosen

    def _variant_name(self, button: Locator, index: int) -> str:
        """Return the picker's label (e.g. 'Size'), or 'variant_<index>' if it has none."""
        label = button.locator(self.VARIANT_LABEL_SELECTOR)
        if label.count() == 0:
            return f"variant_{index}"
        return label.first.inner_text().strip(self.VARIANT_LABEL_TRIM_CHARS)

    def _close_listbox(self, button: Locator) -> None:
        """Close the dropdown if it stayed open (eBay keeps it open when the already-selected value is chosen)."""
        if button.get_attribute(self.EXPANDED_ATTRIBUTE) == "true":
            self.page.keyboard.press("Escape")
        button.and_(self.page.locator(self.COLLAPSED_SELECTOR)).wait_for(state="visible")

    @staticmethod
    def _is_selectable(option: Locator, text: str) -> bool:
        """Return True for an enabled, in-stock, non-placeholder listbox option (``text`` = its inner text)."""
        disabled = option.get_attribute("aria-disabled") == "true" or "disabled" in (option.get_attribute("class") or "")
        return not disabled and not PLACEHOLDER_OPTION_PATTERN.match(text) and not UNAVAILABLE_OPTION_PATTERN.search(text)
