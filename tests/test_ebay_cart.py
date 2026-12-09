"""End-to-end eBay cart scenario (data-driven).

Responsible for:
    One test, parametrized from data/search_scenarios.yaml (test id =
    scenario id), that calls the flow functions in the order of the
    assignment example: authenticate -> search -> add to cart -> assert total.

Must NOT:
    Contain locators, Playwright calls, hardcoded test inputs, or business
    logic.

Uses layers:
    flows (via fixtures); utils.data_loader (load_scenarios); utils.models.
"""
from __future__ import annotations

import allure
import pytest

from flows.auth_flow import AuthFlow
from flows.cart_flow import CartFlow
from flows.search_flow import SearchFlow
from utils.data_loader import load_scenarios
from utils.models import Scenario

SCENARIOS: list[Scenario] = load_scenarios()


@allure.feature("Cart")
@allure.story("Search under price, add to cart, verify total")
@pytest.mark.e2e
@pytest.mark.parametrize("scenario", SCENARIOS, ids=[s.id for s in SCENARIOS])
def test_cart_total_within_budget(
    scenario: Scenario,
    auth_flow: AuthFlow,
    search_flow: SearchFlow,
    cart_flow: CartFlow,
) -> None:
    """Search, add items under the price limit to the cart, and verify the cart total."""
    auth_flow.login_or_guest()

    urls = search_flow.search_items_by_name_under_price(scenario.query, scenario.max_price, scenario.limit)
    assert urls, f"No item priced <= {scenario.max_price} found for '{scenario.query}'"

    cart_flow.add_items_to_cart(urls)
    # Only items actually added count; the check fails if nothing was added.
    cart_flow.assert_cart_total_not_exceeds(scenario.max_price, len(cart_flow.added_urls))
