"""Unit tests for utils.price_parser (offline, no browser).

Responsible for:
    Verifying parse_price on single prices, thousands separators, multiple
    currencies (USD/ILS/EUR/GBP/CAD), ranges (upper bound) and invalid input.

Must NOT:
    Open a browser or hit the network.

Uses layers:
    utils (price_parser, models).
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from utils.models import CurrencyMismatchError, Money, PriceParseError
from utils.price_parser import parse_price


@pytest.mark.unit
@pytest.mark.parametrize(
    ("text", "expected_amount", "expected_currency"),
    [
        ("$1,234.56", Decimal("1234.56"), "USD"),
        ("US $10.00", Decimal("10.00"), "USD"),
        ("ILS 99.90", Decimal("99.90"), "ILS"),
        ("ILS 1,299.00", Decimal("1299.00"), "ILS"),
        ("₪ 50", Decimal("50"), "ILS"),
        ("₪1,234.50", Decimal("1234.50"), "ILS"),
        ("€12,50", Decimal("12.50"), "EUR"),
        ("EUR 1.234,56", Decimal("1234.56"), "EUR"),
        ("£7.99", Decimal("7.99"), "GBP"),
        ("C $5.00", Decimal("5.00"), "CAD"),
        ("$1,000", Decimal("1000"), "USD"),
        ("  $19.99  ", Decimal("19.99"), "USD"),
        ("$10.00 to $20.00", Decimal("20.00"), "USD"),
        ("ILS 35.00 to ILS 120.50", Decimal("120.50"), "ILS"),
        ("$5.00 - $8.00", Decimal("8.00"), "USD"),
    ],
)
def test_parse_price_valid(text: str, expected_amount: Decimal, expected_currency: str) -> None:
    """parse_price returns the expected amount (upper bound for ranges) and currency."""
    assert parse_price(text) == Money(expected_amount, expected_currency)


@pytest.mark.unit
@pytest.mark.parametrize("text", ["", "   ", "Free", "Price not available", "$"])
def test_parse_price_invalid_raises(text: str) -> None:
    """parse_price raises PriceParseError for text without a currency or a number."""
    with pytest.raises(PriceParseError):
        parse_price(text)


@pytest.mark.unit
def test_money_comparison_same_currency() -> None:
    """Money values with the same currency compare by amount."""
    assert Money(Decimal("10"), "USD") <= Money(Decimal("10"), "USD")
    assert Money(Decimal("9.99"), "USD") < Money(Decimal("10"), "USD")


@pytest.mark.unit
def test_money_comparison_different_currency_raises() -> None:
    """Comparing different currencies is an error, not a silent wrong answer."""
    with pytest.raises(CurrencyMismatchError):
        _ = Money(Decimal("10"), "USD") <= Money(Decimal("10"), "ILS")
