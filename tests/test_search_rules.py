"""Unit tests for the item-selection rule of SearchFlow (offline, no browser).

Responsible for:
    Verifying that result items are kept only when priced <= the budget (as
    Money), that already-collected URLs and repeats on the same page are
    dropped, and that a price in
    another currency raises CurrencyMismatchError.

Must NOT:
    Open a browser or hit the network.

Uses layers:
    flows (SearchFlow._qualifying_items); utils.models.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from flows.search_flow import SearchFlow
from utils.models import CurrencyMismatchError, Money, ResultItem

BUDGET: Money = Money(Decimal("15"), "ILS")


def _item(item_id: str, amount: str, currency: str = "ILS") -> ResultItem:
    """Build a ResultItem with the given id and price."""
    return ResultItem(url=f"https://www.ebay.com/itm/{item_id}", title=item_id, price=Money(Decimal(amount), currency))


@pytest.mark.unit
def test_keeps_items_within_budget_and_drops_seen_urls() -> None:
    """Items above the budget and already-collected URLs are filtered out; the boundary price is kept."""
    items = [_item("1", "9.99"), _item("2", "15.00"), _item("3", "15.01"), _item("4", "3")]
    seen = {"https://www.ebay.com/itm/4"}
    assert [i.title for i in SearchFlow._qualifying_items(items, BUDGET, seen)] == ["1", "2"]


@pytest.mark.unit
def test_same_url_twice_on_one_page_is_kept_once() -> None:
    """eBay can list an item twice on one page; collecting it twice would add it to the cart twice."""
    items = [_item("1", "5"), _item("1", "5"), _item("2", "6")]
    seen: set[str] = set()
    assert [i.title for i in SearchFlow._qualifying_items(items, BUDGET, seen)] == ["1", "2"]
    assert seen == set(), "the caller's set must not be modified"


@pytest.mark.unit
def test_price_in_other_currency_raises() -> None:
    """A price shown in another currency than the budget is an error, not a bare-number comparison."""
    with pytest.raises(CurrencyMismatchError, match="EBAY_CURRENCY"):
        SearchFlow._qualifying_items([_item("1", "5", "USD")], BUDGET, set())
