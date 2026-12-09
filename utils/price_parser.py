"""Price text parser.

Responsible for:
    Turning a displayed price string into ``Money``. Supported formats:
    "$1,234.56", "US $10.00", "ILS 99.90", "₪ 50", "€12,50", "C $5.00" and
    ranges such as "$10.00 to $20.00" (the UPPER bound is returned, so a
    randomly chosen variant can never exceed the budget).

Must NOT:
    Know about eBay pages, locators or the browser.

Uses layers:
    utils.models (Money, PriceParseError).
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from utils.models import Money, PriceParseError

# Longer prefixes first so "US $" wins over "$".
CURRENCY_SYMBOLS: dict[str, str] = {
    "US $": "USD",
    "AU $": "AUD",
    "C $": "CAD",
    "$": "USD",
    "₪": "ILS",
    "€": "EUR",
    "£": "GBP",
}
ISO_CODE_PATTERN: re.Pattern[str] = re.compile(r"\b(USD|ILS|NIS|EUR|GBP|CAD|AUD)\b")
ISO_ALIASES: dict[str, str] = {"NIS": "ILS"}
RANGE_PATTERN: re.Pattern[str] = re.compile(r"\s+to\s+|\s+[-–]\s+", re.IGNORECASE)
# Digits, optionally grouped with "," "." or non-breaking/thin spaces (never a plain space,
# so two separate numbers are not merged).
NUMBER_PATTERN: re.Pattern[str] = re.compile(r"\d(?:[\d,.  ]*\d)?")
GROUP_SPACES: tuple[str, ...] = (" ", " ")
THOUSANDS_GROUP_LENGTH: int = 3


def parse_price(text: str) -> Money:
    """Parse a price or price range string and return Money (upper bound for ranges)."""
    if not text or not text.strip():
        raise PriceParseError("Empty price text")

    parts = [part for part in RANGE_PATTERN.split(text.strip()) if part.strip()]
    currency = _detect_currency(text)
    amounts = [_parse_amount(part) for part in parts]
    return Money(amount=max(amounts), currency=currency)


def _detect_currency(text: str) -> str:
    """Return the ISO currency code found in the text."""
    iso_match = ISO_CODE_PATTERN.search(text.upper())
    if iso_match:
        code = iso_match.group(1)
        return ISO_ALIASES.get(code, code)

    compact = " ".join(text.split())
    for symbol, code in CURRENCY_SYMBOLS.items():
        if symbol in compact:
            return code
    raise PriceParseError(f"No currency found in price text: {text!r}")


def _parse_amount(text: str) -> Decimal:
    """Extract the numeric amount from a single price string (handles thousands separators)."""
    match = NUMBER_PATTERN.search(text)
    if not match:
        raise PriceParseError(f"No number found in price text: {text!r}")

    token = match.group(0)
    for space in GROUP_SPACES:
        token = token.replace(space, "")
    normalized = _normalize_separators(token)
    try:
        return Decimal(normalized)
    except InvalidOperation as error:
        raise PriceParseError(f"Invalid number {token!r} in {text!r}") from error


def _normalize_separators(token: str) -> str:
    """Convert a number with ',' / '.' separators to a plain 'digits.decimals' string."""
    has_comma, has_dot = "," in token, "." in token
    if has_comma and has_dot:
        decimal_sep = "," if token.rfind(",") > token.rfind(".") else "."
        group_sep = "." if decimal_sep == "," else ","
        return token.replace(group_sep, "").replace(decimal_sep, ".")
    if has_comma:
        head, _, tail = token.rpartition(",")
        is_decimal_comma = token.count(",") == 1 and len(tail) != THOUSANDS_GROUP_LENGTH
        return f"{head}.{tail}" if is_decimal_comma else token.replace(",", "")
    if token.count(".") > 1:
        return token.replace(".", "")
    return token
