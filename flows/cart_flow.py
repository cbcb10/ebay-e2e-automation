"""Cart flow (core functions #3 and #4).

Responsible for:
    add_items_to_cart: open each URL in a new tab, skip unavailable items
    (logged), select random variants, add to cart, screenshot + log per item,
    close the tab and return to the results tab.
    assert_cart_total_not_exceeds: open the cart, save a screenshot, assert
    the cart holds exactly the items this test added and that their
    subtotal (Money, Settings.currency) <= budget_per_item * items_count.

Must NOT:
    Hold raw locators.

Uses layers:
    pages (ProductPage, CartPage); utils (logger, models); config.Settings.
"""
from __future__ import annotations

from decimal import Decimal

import allure
from playwright.sync_api import Page
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from config.settings import Settings
from pages.cart_page import CartPage
from pages.product_page import ProductPage
from utils.logger import get_logger
from utils.models import CurrencyMismatchError, ItemUnavailableError, Money

log = get_logger("CartFlow")


class CartFlow:
    """Business actions around the shopping cart."""

    def __init__(self, page: Page, settings: Settings) -> None:
        """Store the main (results) page and settings."""
        self.page = page
        self.settings = settings
        self.added_urls: list[str] = []
        self.skipped: dict[str, str] = {}

    @allure.step("Precondition: empty the cart")
    def empty_cart(self) -> None:
        """Remove all items so the cart total reflects only this test (needed when the cart is shared)."""
        cart_page = CartPage(self.page, self.settings)
        cart_page.open_cart()
        if cart_page.is_empty():
            log.info("Cart already empty")
            return
        removed = cart_page.remove_all_items()
        log.info("Removed %d leftover item(s) from the cart", removed)

    @allure.step("Add {urls} to cart")
    def add_items_to_cart(self, urls: list[str]) -> None:
        """Add every available item to the cart, skipping unavailable ones."""
        for index, url in enumerate(urls, start=1):
            with allure.step(f"Item {index}/{len(urls)}: {url}"):
                if self._add_single_item(url, index):
                    self.added_urls.append(url)
        log.info("Added %d/%d items, skipped %d: %s", len(self.added_urls), len(urls), len(self.skipped), self.skipped)

    @allure.step("Assert cart total <= {budget_per_item} x {items_count}")
    def assert_cart_total_not_exceeds(self, budget_per_item: float, items_count: int) -> None:
        """Assert the cart holds exactly ``items_count`` items and their subtotal <= budget_per_item * items_count.

        ``items_count`` is the number of items this test actually added (``added_urls``), so skipped items
        do not inflate the threshold. Nothing added, a different number of cart lines, or a cart total in
        another currency than Settings.currency all fail the check.
        """
        assert items_count > 0, f"No item was added to the cart, nothing to verify (skipped: {self.skipped})"
        cart_page = CartPage(self.page, self.settings)
        cart_page.open_cart()
        cart_page.screenshot("cart")

        items_in_cart = 0 if cart_page.is_empty() else cart_page.get_items_count()
        assert items_in_cart == items_count, (
            f"Cart has {items_in_cart} line item(s), expected the {items_count} added by this test"
        )

        threshold = Money(Decimal(str(budget_per_item)) * items_count, self.settings.currency)
        subtotal = cart_page.get_subtotal()
        order_subtotal = cart_page.get_order_subtotal()
        log.info("Cart items subtotal %s (order subtotal incl. shipping %s) | threshold %s x %d = %s | items in cart: %d",
                 subtotal, order_subtotal, budget_per_item, items_count, threshold, items_in_cart)
        allure.attach(
            f"items in cart = {items_in_cart} (added by this test: {items_count})\n"
            f"items subtotal (checked)      = {subtotal}\n"
            f"order subtotal incl. shipping = {order_subtotal} (not checked: shipping depends on location)\n"
            f"threshold = {budget_per_item} x {items_count} = {threshold}",
            name="cart_total_check", attachment_type=allure.attachment_type.TEXT,
        )
        if subtotal.currency != threshold.currency:
            raise CurrencyMismatchError(
                f"Cart total is in {subtotal.currency}, the budget is in {threshold.currency}. "
                "Set EBAY_CURRENCY (or 'currency' in config.yaml) to the currency eBay displays."
            )
        assert subtotal <= threshold, (
            f"Cart items subtotal {subtotal} exceeds {budget_per_item} x {items_count} = {threshold}"
        )

    def _add_single_item(self, url: str, index: int) -> bool:
        """Open one URL in a new tab and add it to the cart; return False if it was skipped."""
        tab = self.page.context.new_page()
        product_page = ProductPage(tab, self.settings)
        try:
            product_page.open(url)
            product_page.wait_loaded()
            if not product_page.is_available():
                raise ItemUnavailableError("listing ended / out of stock / no 'Add to cart' button")

            variants = product_page.select_random_variants(seed=self.settings.random_seed + index)
            product_page.add_to_cart()
            product_page.screenshot(f"item_{index}_added")
            log.info("ADDED item %d: %s | variants=%s | %s", index, product_page.get_title()[:60], variants or "none", url)
            return True
        except (ItemUnavailableError, PlaywrightTimeoutError) as error:
            reason = f"{type(error).__name__}: {str(error).splitlines()[0]}"
            self.skipped[url] = reason
            product_page.screenshot(f"item_{index}_skipped")
            log.warning("SKIPPED item %d: %s | %s", index, reason, url)
            log.debug("Full skip details for %s:\n%s", url, error)
            return False
        finally:
            tab.close()
            self.page.bring_to_front()
