"""Unit tests for the paging loop of SearchFlow (offline, fake page objects, no browser).

Responsible for:
    Verifying that search_items_by_name_under_price collects across pages
    until ``limit``, stops when there is no next page (fewer or zero items
    are valid), stops at MAX_PAGES, and never collects the same URL twice.

Must NOT:
    Open a browser or hit the network.

Uses layers:
    flows (search_flow, with its page objects replaced by fakes); utils.models.
"""
from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

from flows import search_flow
from flows.search_flow import MAX_PAGES, SearchFlow
from utils.models import Money, ResultItem

CURRENCY: str = "ILS"


def _item(item_id: int, amount: str) -> ResultItem:
    """Build a ResultItem priced in the test currency."""
    return ResultItem(url=f"https://www.ebay.com/itm/{item_id}", title=str(item_id),
                      price=Money(Decimal(amount), CURRENCY))


class FakeHomePage:
    """Stands in for HomePage: opening and searching do nothing."""

    def __init__(self, page: Any, settings: Any) -> None:
        """Accept the same arguments as the real page object."""

    def open_home(self) -> None:
        """Do nothing."""

    def search(self, query: str) -> None:
        """Do nothing."""


class FakeResultsPage:
    """Stands in for SearchResultsPage: serves a fixed list of result pages."""

    pages: list[list[ResultItem]] = []

    def __init__(self, page: Any, settings: Any) -> None:
        """Start on the first result page."""
        self.index = 0
        self.next_clicks = 0

    def wait_loaded(self) -> None:
        """Do nothing."""

    def apply_price_filter(self, min_price: float | None, max_price: float | None) -> None:
        """Do nothing (the flow still filters by price itself)."""

    def get_items(self) -> list[ResultItem]:
        """Return the items of the current page."""
        return self.pages[self.index]

    def has_next_page(self) -> bool:
        """Return True while there is another page."""
        return self.index + 1 < len(self.pages)

    def go_to_next_page(self) -> None:
        """Move to the next page."""
        self.index += 1
        self.next_clicks += 1


@pytest.fixture
def make_flow(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Return a factory: given result pages, build a SearchFlow that uses the fake page objects."""
    monkeypatch.setattr(search_flow, "HomePage", FakeHomePage)
    monkeypatch.setattr(search_flow, "SearchResultsPage", FakeResultsPage)

    def factory(pages: list[list[ResultItem]]) -> SearchFlow:
        """Load the fake result pages and return a SearchFlow with minimal settings."""
        FakeResultsPage.pages = pages
        return SearchFlow(page=None, settings=SimpleNamespace(currency=CURRENCY))  # type: ignore[arg-type]

    return factory


@pytest.mark.unit
def test_collects_across_pages_until_limit(make_flow: Any) -> None:
    """Too few qualifying items on page 1 -> page 2 is used; collection stops as soon as limit is reached."""
    flow = make_flow([[_item(1, "5"), _item(2, "99")], [_item(3, "6"), _item(4, "7"), _item(5, "8")], [_item(6, "1")]])
    urls = flow.search_items_by_name_under_price("cable", 15, limit=3)
    assert urls == [f"https://www.ebay.com/itm/{i}" for i in (1, 3, 4)]
    assert flow.results_page.next_clicks == 1


@pytest.mark.unit
def test_returns_what_was_found_when_pages_run_out(make_flow: Any) -> None:
    """No next page -> return the items found so far; zero items is a valid result."""
    assert make_flow([[_item(1, "5")]]).search_items_by_name_under_price("cable", 15, limit=3) == [
        "https://www.ebay.com/itm/1"
    ]
    assert make_flow([[_item(1, "99")]]).search_items_by_name_under_price("cable", 15, limit=3) == []


@pytest.mark.unit
def test_stops_at_max_pages(make_flow: Any) -> None:
    """Endless pages without qualifying items -> the flow stops after MAX_PAGES pages."""
    flow = make_flow([[_item(page, "99")] for page in range(MAX_PAGES + 5)])
    assert flow.search_items_by_name_under_price("cable", 15, limit=3) == []
    assert flow.results_page.next_clicks == MAX_PAGES - 1


@pytest.mark.unit
def test_same_url_on_two_pages_and_twice_on_one_page_is_collected_once(make_flow: Any) -> None:
    """A URL repeated on the same page or on a later page is collected only once."""
    flow = make_flow([[_item(1, "5"), _item(1, "5")], [_item(1, "5"), _item(2, "6")]])
    assert flow.search_items_by_name_under_price("cable", 15, limit=3) == [
        "https://www.ebay.com/itm/1", "https://www.ebay.com/itm/2"
    ]
