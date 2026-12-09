"""Cart flow (core functions #3 and #4).

Responsible for:
    add_items_to_cart: open each URL in a new tab, skip unavailable items
    (logged), choose a random available value for every variant (seeded per
    test, the seed is logged so a run can be replayed), add to cart,
    screenshot + log per item, close the tab and return to the results tab.
    assert_cart_total_not_exceeds: open the cart, save a screenshot, assert
    the cart holds exactly the items this test added and that their
    subtotal (Money, Settings.currency) <= budget_per_item * items_count.

Must NOT:
    Hold raw locators.

Uses layers:
    pages (ProductPage, CartPage); utils (logger, models, random_selector); config.Settings.
"""
from __future__ import annotations

import random
from decimal import Decimal

import allure
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from config.settings import CURRENCY_MISMATCH_HINT, Settings
from pages.cart_page import CartPage
from pages.product_page import ProductPage
from utils.logger import get_logger
from utils.models import CurrencyMismatchError, ItemUnavailableError, Money
from utils.random_selector import pick_random

SEED_UPPER_BOUND: int = 1_000_000
log = get_logger("CartFlow")


def _first_line(error: BaseException) -> str:
    """Return the first line of an error message (Playwright messages contain long call logs)."""
    lines = str(error).splitlines()
    return lines[0] if lines else type(error).__name__


class CartFlow:
    """Business actions around the shopping cart."""

    def __init__(self, page: Page, settings: Settings) -> None:
        """Store the main (results) page and settings, and fix the variant seed of this test."""
        self.page = page
        self.settings = settings
        self.added_urls: list[str] = []
        self.skipped: dict[str, str] = {}
        # Configured seed = replay; none = a new seed per test (logged, so any run can be replayed).
        self.variant_seed: int = (
            settings.random_seed if settings.random_seed is not None else random.randrange(SEED_UPPER_BOUND)
        )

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

    def add_items_to_cart(self, urls: list[str]) -> None:
        """Add every available item to the cart, skipping unavailable ones."""
        with allure.step(f"Add {len(urls)} item(s) to cart"):
            log.info("Variant seed %d (replay with EBAY_RANDOM_SEED=%d)", self.variant_seed, self.variant_seed)
            allure.attach(str(self.variant_seed), name="variant_seed", attachment_type=allure.attachment_type.TEXT)
            for index, url in enumerate(urls, start=1):
                with allure.step(f"Item {index}/{len(urls)}: {url}"):
                    if self._add_single_item(url, index):
                        self.added_urls.append(url)
            log.info("Added %d/%d items, skipped %d: %s",
                     len(self.added_urls), len(urls), len(self.skipped), self.skipped)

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
        try:
            within_budget = subtotal <= threshold
        except CurrencyMismatchError as error:
            raise CurrencyMismatchError(
                f"Cart total is in {subtotal.currency}, the budget is in {threshold.currency}. {CURRENCY_MISMATCH_HINT}"
            ) from error
        assert within_budget, (
            f"Cart items subtotal {subtotal} exceeds {budget_per_item} x {items_count} = {threshold}"
        )

    def _add_single_item(self, url: str, index: int) -> bool:
        """Open one URL in a new tab and add it to the cart; return False if it was skipped.

        Only item-level problems skip an item: an unavailable listing, or a timeout while choosing
        variants / adding to cart. Anything else (e.g. the item page does not load, bot protection)
        fails the test.
        """
        tab = self.page.context.new_page()
        product_page = ProductPage(tab, self.settings)
        rng = random.Random(self.variant_seed + index)
        try:
            product_page.open(url)
            product_page.wait_loaded()
            if not product_page.is_available():
                raise ItemUnavailableError("listing ended / out of stock / no 'Add to cart' button")
            try:
                variants = product_page.select_variants(lambda _name, options: pick_random(options, rng))
                product_page.add_to_cart()
            except PlaywrightTimeoutError as error:
                raise ItemUnavailableError(f"variant selection / add to cart timed out: {_first_line(error)}") from error

            product_page.screenshot(f"item_{index}_added")
            log.info("ADDED item %d: %s | variants=%s | %s", index, product_page.get_title()[:60], variants or "none", url)
            return True
        except ItemUnavailableError as error:
            reason = _first_line(error)
            self.skipped[url] = reason
            log.warning("SKIPPED item %d: %s | %s", index, reason, url)
            log.debug("Full skip details for %s:\n%s", url, error.__cause__ or error)
            self._screenshot_best_effort(product_page, f"item_{index}_skipped")
            return False
        finally:
            if not tab.is_closed():
                tab.close()
            self.page.bring_to_front()

    @staticmethod
    def _screenshot_best_effort(product_page: ProductPage, name: str) -> None:
        """Take a screenshot, logging (not raising) a failure, so it never hides why an item was skipped."""
        try:
            product_page.screenshot(name)
        except PlaywrightError as error:
            log.warning("Could not take screenshot '%s': %s", name, _first_line(error))
