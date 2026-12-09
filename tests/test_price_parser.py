"""Unit tests for utils.price_parser (offline, no browser).

Responsible for:
    Verifying parse_price on single prices, thousands separators, multiple
    currencies (USD/ILS/EUR/GBP), ranges (upper bound) and invalid input.

Must NOT:
    Open a browser or hit the network.

Uses layers:
    utils (price_parser, models).
"""
from __future__ import annotations

from decimal import Decimal

import pytest


@pytest.mark.unit
@pytest.mark.parametrize(
    ("text", "expected_amount", "expected_currency"),
    [
        ("$1,234.56", Decimal("1234.56"), "USD"),
        ("US $10.00", Decimal("10.00"), "USD"),
        ("ILS 99.90", Decimal("99.90"), "ILS"),
        ("₪ 50", Decimal("50"), "ILS"),
        ("$10.00 to $20.00", Decimal("20.00"), "USD"),
    ],
)
def test_parse_price_valid(text: str, expected_amount: Decimal, expected_currency: str) -> None:
    """parse_price returns the expected amount (upper bound for ranges) and currency."""
    raise NotImplementedError


@pytest.mark.unit
@pytest.mark.parametrize("text", ["", "Free", "Price not available"])
def test_parse_price_invalid_raises(text: str) -> None:
    """parse_price raises PriceParseError for text without a number."""
    raise NotImplementedError
