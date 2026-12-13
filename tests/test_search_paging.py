"""Unit tests for the paging loop of SearchFlow (offline, fake page objects, no browser).

Responsible for:
    Verifying that search_items_by_name_under_price collects across pages
    until ``limit``, goes through every page until "Next" ends when there is
    no cap (fewer or zero items are valid), keeps paging past pages with new
    but over-budget items, stops on a repeated page URL (next or landed) or a
    page with no new item URLs, honours Settings.max_search_pages, and never
    collects the same URL twice. Also checks SearchResultsPage.normalize_page_url.

Must NOT:
    Open a browser or hit the network.

Uses layers:
    flows (search_flow, with its page objects replaced by fakes); pages
    (SearchResultsPage.normalize_page_url, a pure function); utils.models.
"""
from __future__ import annotations

import logging
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

from flows import search_flow
from flows.search_flow import SearchFlow
from pages.search_results_page import SearchResultsPage
from utils.models import Money, ResultItem

CURRENCY: str = "ILS"
SEARCH_URL: str = "https://www.ebay.com/sch/i.html?_nkw=cable&_udhi=15"


def _item(item_id: int, amount: str) -> ResultItem:
    """Build a ResultItem priced in the test currency."""
    return ResultItem(url=f"https://www.ebay.com/itm/{item_id}", title=str(item_id),
                      price=Money(Decimal(amount), CURRENCY))


def _expensive_pages(count: int) -> list[list[ResultItem]]:
    """Return ``count`` result pages, each with one new item over the test budget (15)."""
    return [[_item(page, "99")] for page in range(1, count + 1)]


class FakeHomePage:
    """Stands in for HomePage: opening and searching do nothing."""

    def __init__(self, page: Any, settings: Any) -> None:
        """Accept the same arguments as the real page object."""

    def open_home(self) -> None:
        """Do nothing."""

    def search(self, query: str) -> None:
        """Do nothing."""


class FakeResultsPage:
    """Stands in for SearchResultsPage: serves a fixed list of result pages.

    ``page_urls[i]`` is the URL of page i (default: ``&_pgn=i+1``); ``next_urls[i]`` is where page i's
    "Next" link points (default: the next page's URL, None on the last page). Clicking "Next" always
    lands on the next entry of ``pages`` / ``page_urls``, so a "Next" that redirects can be simulated.
    """

    pages: list[list[ResultItem]] = []
    page_urls: list[str] = []
    next_urls: list[str | None] = []

    def __init__(self, page: Any, settings: Any) -> None:
        """Start on the first result page."""
        self.index = 0
        self.next_clicks = 0

    def wait_loaded(self) -> None:
        """Do nothing."""

    def apply_price_filter(self, min_price: float | None, max_price: float | None) -> None:
        """Do nothing (the flow still filters by price itself)."""

    def current_url(self) -> str:
        """Return the URL of the current page."""
        return self.page_urls[self.index]

    def get_items(self) -> list[ResultItem]:
        """Return the items of the current page."""
        return self.pages[self.index]

    def next_page_url(self) -> str | None:
        """Return where 'Next' points, or None on the last page."""
        return self.next_urls[self.index]

    def go_to_next_page(self) -> None:
        """Move to the next page."""
        self.index += 1
        self.next_clicks += 1


@pytest.fixture
def make_flow(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Return a factory: given result pages (and optional URLs / cap), build a SearchFlow with fake page objects."""
    monkeypatch.setattr(search_flow, "HomePage", FakeHomePage)
    monkeypatch.setattr(search_flow, "SearchResultsPage", FakeResultsPage)

    def factory(pages: list[list[ResultItem]], page_urls: list[str] | None = None,
                next_urls: list[str | None] | None = None, max_search_pages: int | None = None) -> SearchFlow:
        """Load the fake result pages and return a SearchFlow with minimal settings."""
        urls = page_urls or [f"{SEARCH_URL}&_pgn={number}" for number in range(1, len(pages) + 1)]
        FakeResultsPage.pages = pages
        FakeResultsPage.page_urls = urls
        FakeResultsPage.next_urls = next_urls or [*urls[1:], None]
        settings = SimpleNamespace(currency=CURRENCY, max_search_pages=max_search_pages)
        return SearchFlow(page=None, settings=settings)  # type: ignore[arg-type]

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
def test_goes_through_many_pages_until_next_ends(make_flow: Any) -> None:
    """No cap: 25 pages are read until 'Next' ends, and the only cheap item (on the last page) is collected."""
    flow = make_flow([*_expensive_pages(24), [_item(25, "5")]])
    assert flow.search_items_by_name_under_price("cable", 15, limit=3) == ["https://www.ebay.com/itm/25"]
    assert flow.results_page.next_clicks == 24


@pytest.mark.unit
def test_page_with_new_but_expensive_items_does_not_stop_paging(make_flow: Any) -> None:
    """Pages whose items are all new but over budget are normal: paging continues to the cheap items."""
    flow = make_flow([[_item(1, "99"), _item(2, "50")], [_item(3, "20")], [_item(4, "5"), _item(5, "15")]])
    assert flow.search_items_by_name_under_price("cable", 15, limit=3) == [
        "https://www.ebay.com/itm/4", "https://www.ebay.com/itm/5"
    ]
    assert flow.results_page.next_clicks == 2


@pytest.mark.unit
def test_stops_when_next_points_to_a_visited_page(make_flow: Any, caplog: pytest.LogCaptureFixture) -> None:
    """'Next' on page 2 points back to page 1 -> stop with a warning instead of looping."""
    flow = make_flow(_expensive_pages(3), page_urls=["p1", "p2", "p3"], next_urls=["p2", "p1", None])
    with caplog.at_level(logging.WARNING):
        assert flow.search_items_by_name_under_price("cable", 15, limit=3) == []
    assert flow.results_page.next_clicks == 1
    assert "already visited page" in caplog.text


@pytest.mark.unit
def test_stops_when_next_lands_on_a_visited_page(make_flow: Any, caplog: pytest.LogCaptureFixture) -> None:
    """'Next' looks new but lands on an already visited page (redirect) -> stop with a warning."""
    flow = make_flow(_expensive_pages(3), page_urls=["p1", "p2", "p1"], next_urls=["p2", "p3", None])
    with caplog.at_level(logging.WARNING):
        assert flow.search_items_by_name_under_price("cable", 15, limit=3) == []
    assert flow.results_page.next_clicks == 2
    assert "was already visited" in caplog.text


@pytest.mark.unit
def test_stops_when_a_page_repeats_the_items_of_an_earlier_page(make_flow: Any,
                                                                caplog: pytest.LogCaptureFixture) -> None:
    """Page 2 has a new URL but shows only items already seen on page 1 -> stop; page 3 is never opened."""
    flow = make_flow([[_item(1, "99"), _item(2, "5")], [_item(2, "5"), _item(1, "99")], [_item(3, "5")]])
    with caplog.at_level(logging.WARNING):
        assert flow.search_items_by_name_under_price("cable", 15, limit=3) == ["https://www.ebay.com/itm/2"]
    assert flow.results_page.next_clicks == 1
    assert "no item URL that was not already seen" in caplog.text


@pytest.mark.unit
def test_stops_on_an_empty_page_that_still_has_next(make_flow: Any) -> None:
    """A page with no result cards but an enabled 'Next' has no new item URLs -> stop."""
    flow = make_flow([[_item(1, "99")], [], [_item(2, "5")]])
    assert flow.search_items_by_name_under_price("cable", 15, limit=3) == []
    assert flow.results_page.next_clicks == 1


@pytest.mark.unit
def test_max_search_pages_caps_paging(make_flow: Any, caplog: pytest.LogCaptureFixture) -> None:
    """max_search_pages=3 -> only 3 of 10 pages are read, with a warning that the result may be partial."""
    flow = make_flow(_expensive_pages(10), max_search_pages=3)
    with caplog.at_level(logging.WARNING):
        assert flow.search_items_by_name_under_price("cable", 15, limit=3) == []
    assert flow.results_page.next_clicks == 2
    assert "max_search_pages" in caplog.text and "partial" in caplog.text


@pytest.mark.unit
def test_max_search_pages_none_means_no_cap(make_flow: Any) -> None:
    """max_search_pages=None -> all 40 pages are read."""
    flow = make_flow(_expensive_pages(40), max_search_pages=None)
    assert flow.search_items_by_name_under_price("cable", 15, limit=3) == []
    assert flow.results_page.next_clicks == 39


@pytest.mark.unit
def test_same_url_on_two_pages_and_twice_on_one_page_is_collected_once(make_flow: Any) -> None:
    """A URL repeated on the same page or on a later page is collected only once."""
    flow = make_flow([[_item(1, "5"), _item(1, "5")], [_item(1, "5"), _item(2, "6")]])
    assert flow.search_items_by_name_under_price("cable", 15, limit=3) == [
        "https://www.ebay.com/itm/1", "https://www.ebay.com/itm/2"
    ]


@pytest.mark.unit
def test_normalize_page_url_ignores_tracking_params_only() -> None:
    """Tracking params, param order, host case and fragment are ignored; a different page number is not."""
    page_2 = "https://www.ebay.com/sch/i.html?_nkw=cable&_udhi=15&_pgn=2"
    same_page = "https://WWW.eBay.com/sch/i.html?_pgn=2&_trksid=p123&_udhi=15&rt=nc&_from=R40&_nkw=cable#top"
    page_3 = "https://www.ebay.com/sch/i.html?_nkw=cable&_udhi=15&_pgn=3&_trksid=p123"
    normalize = SearchResultsPage.normalize_page_url
    assert normalize(page_2) == normalize(same_page)
    assert normalize(page_2) != normalize(page_3)
