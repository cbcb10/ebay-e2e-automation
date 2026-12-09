"""Cart flow (core functions #3 and #4).

Responsible for:
    add_items_to_cart: open each URL in a new tab, skip unavailable items
    (logged), select random variants, add to cart, screenshot + log per item,
    close the tab and return to the results tab.
    assert_cart_total_not_exceeds: open the cart, read the displayed
    subtotal, assert subtotal <= budget_per_item * items_count, and save a
    screenshot of the cart.

Must NOT:
    Hold raw locators.

Uses layers:
    pages (ProductPage, CartPage); utils (logger, screenshot, models); config.Settings.
"""
from __future__ import annotations

import allure
from playwright.sync_api import Page

from config.settings import Settings


class CartFlow:
    """Business actions around the shopping cart."""

    def __init__(self, page: Page, settings: Settings) -> None:
        """Store the main (results) page and settings."""
        raise NotImplementedError

    @allure.step("Add {urls} to cart")
    def add_items_to_cart(self, urls: list[str]) -> None:
        """Add every available item to the cart, skipping unavailable ones."""
        raise NotImplementedError

    @allure.step("Assert cart total <= {budget_per_item} x {items_count}")
    def assert_cart_total_not_exceeds(self, budget_per_item: float, items_count: int) -> None:
        """Assert the cart subtotal does not exceed budget_per_item * items_count."""
        raise NotImplementedError

    def _add_single_item(self, url: str, index: int) -> bool:
        """Open one URL in a new tab and add it to the cart; return False if it was skipped."""
        raise NotImplementedError
