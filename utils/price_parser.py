"""Price text parser.

Responsible for:
    Turning a displayed price string into ``Money``. Supported formats:
    "$1,234.56", "US $10.00", "ILS 99.90", "₪ 50", "€12,50" and ranges such
    as "$10.00 to $20.00" (the UPPER bound is returned, so a randomly chosen
    variant can never exceed the budget).

Must NOT:
    Know about eBay pages, locators or the browser.

Uses layers:
    utils.models (Money, PriceParseError).
"""
from __future__ import annotations

from decimal import Decimal

from utils.models import Money

CURRENCY_SYMBOLS: dict[str, str] = {
    "US $": "USD",
    "$": "USD",
    "₪": "ILS",
    "ILS": "ILS",
    "€": "EUR",
    "EUR": "EUR",
    "£": "GBP",
    "GBP": "GBP",
}
RANGE_SEPARATOR: str = " to "


def parse_price(text: str) -> Money:
    """Parse a price or price range string and return Money (upper bound for ranges)."""
    raise NotImplementedError


def _detect_currency(text: str) -> str:
    """Return the ISO currency code found in the text."""
    raise NotImplementedError


def _parse_amount(text: str) -> Decimal:
    """Extract the numeric amount from a single price string (handles thousands separators)."""
    raise NotImplementedError
