"""Unit tests for CartFlow.assert_cart_total_not_exceeds (offline, fake cart page, no browser).

Responsible for:
    Verifying the threshold math (budget_per_item x items_count, boundary
    included), the line-count check, the "nothing added" failure, and the
    currency check of the cart total.

Must NOT:
    Open a browser or hit the network.

Uses layers:
    flows (cart_flow, with CartPage replaced by a fake); utils.models.
"""
from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

from flows import cart_flow
from flows.cart_flow import CartFlow
from utils.models import CurrencyMismatchError, Money

CURRENCY: str = "ILS"


class FakeCartPage:
    """Stands in for CartPage: returns the configured line count and subtotal."""

    lines: int = 0
    subtotal: Money = Money(Decimal("0"), CURRENCY)
    opened: bool = False

    def __init__(self, page: Any, settings: Any) -> None:
        """Accept the same arguments as the real page object."""

    def open_cart(self) -> None:
        """Record that the cart was opened."""
        FakeCartPage.opened = True

    def screenshot(self, name: str) -> None:
        """Do nothing."""

    def is_empty(self) -> bool:
        """Return True when the cart has no lines."""
        return self.lines == 0

    def get_items_count(self) -> int:
        """Return the configured number of cart lines."""
        return self.lines

    def get_subtotal(self) -> Money:
        """Return the configured items subtotal."""
        return self.subtotal

    def get_order_subtotal(self) -> Money:
        """Return the items subtotal (shipping is not part of the check)."""
        return self.subtotal


@pytest.fixture
def make_flow(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Return a factory: given cart lines and subtotal, build a CartFlow that reads the fake cart."""
    monkeypatch.setattr(cart_flow, "CartPage", FakeCartPage)

    def factory(lines: int, subtotal: str, currency: str = CURRENCY) -> CartFlow:
        """Configure the fake cart and return a CartFlow with minimal settings."""
        FakeCartPage.lines = lines
        FakeCartPage.subtotal = Money(Decimal(subtotal), currency)
        FakeCartPage.opened = False
        settings = SimpleNamespace(currency=CURRENCY, random_seed=1)
        return CartFlow(page=None, settings=settings)  # type: ignore[arg-type]

    return factory


@pytest.mark.unit
def test_total_equal_to_threshold_passes(make_flow: Any) -> None:
    """Threshold = 15 x 3 = 45.00; a subtotal of exactly 45.00 is within budget."""
    make_flow(lines=3, subtotal="45.00").assert_cart_total_not_exceeds(15, 3)


@pytest.mark.unit
def test_total_above_threshold_fails(make_flow: Any) -> None:
    """A subtotal 0.01 above budget_per_item x items_count fails."""
    with pytest.raises(AssertionError, match="exceeds"):
        make_flow(lines=3, subtotal="45.01").assert_cart_total_not_exceeds(15, 3)


@pytest.mark.unit
def test_threshold_uses_items_count_not_a_fixed_number(make_flow: Any) -> None:
    """The same subtotal passes for 4 items (threshold 120) and fails for 3 (threshold 90)."""
    make_flow(lines=4, subtotal="100").assert_cart_total_not_exceeds(30, 4)
    with pytest.raises(AssertionError, match="exceeds"):
        make_flow(lines=3, subtotal="100").assert_cart_total_not_exceeds(30, 3)


@pytest.mark.unit
def test_line_count_mismatch_fails(make_flow: Any) -> None:
    """The cart must hold exactly the items the test added (e.g. a falsely skipped item is caught)."""
    with pytest.raises(AssertionError, match="2 line item"):
        make_flow(lines=2, subtotal="10").assert_cart_total_not_exceeds(15, 3)


@pytest.mark.unit
def test_nothing_added_fails_without_opening_the_cart(make_flow: Any) -> None:
    """items_count == 0 means nothing was verified, so the check fails before reading the cart."""
    with pytest.raises(AssertionError, match="No item was added"):
        make_flow(lines=0, subtotal="0").assert_cart_total_not_exceeds(15, 0)
    assert not FakeCartPage.opened


@pytest.mark.unit
def test_cart_total_in_other_currency_raises(make_flow: Any) -> None:
    """A cart total in another currency than the budget is an error with a configuration hint."""
    with pytest.raises(CurrencyMismatchError, match="EBAY_CURRENCY"):
        make_flow(lines=1, subtotal="5", currency="USD").assert_cart_total_not_exceeds(15, 1)
