"""Shared domain models and custom exceptions.

Responsible for:
    Plain data containers (``Money``, ``ResultItem``, ``Scenario``) and the
    project's typed exceptions, so every layer speaks the same vocabulary.

Must NOT:
    Contain behaviour that touches the browser, eBay locators, or I/O.

Uses layers:
    None inside the project (standard library only).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


class CaptchaDetectedError(RuntimeError):
    """Raised when eBay serves a captcha / bot-check page."""


class ItemUnavailableError(RuntimeError):
    """Raised when an item cannot be added to the cart (ended, out of stock, no cart button)."""


class PriceParseError(ValueError):
    """Raised when a price string cannot be parsed into Money."""


class AuthError(RuntimeError):
    """Raised when login mode is selected but sign-in fails or credentials are missing."""


class CurrencyMismatchError(ValueError):
    """Raised when two Money values with different currencies are compared."""


@dataclass(frozen=True)
class Money:
    """A monetary amount with its currency code (e.g. USD, ILS)."""

    amount: Decimal
    currency: str

    def _check_same_currency(self, other: Money) -> None:
        """Raise CurrencyMismatchError if ``other`` has a different currency."""
        if self.currency != other.currency:
            raise CurrencyMismatchError(f"Cannot compare {self.currency} with {other.currency}")

    def __le__(self, other: Money) -> bool:
        """Compare two amounts of the same currency."""
        self._check_same_currency(other)
        return self.amount <= other.amount

    def __lt__(self, other: Money) -> bool:
        """Strictly compare two amounts of the same currency."""
        self._check_same_currency(other)
        return self.amount < other.amount

    def __str__(self) -> str:
        """Human-readable form, e.g. '123.45 USD'."""
        return f"{self.amount} {self.currency}"


@dataclass(frozen=True)
class ResultItem:
    """One search-result card: canonical item URL, title and parsed price."""

    url: str
    title: str
    price: Money


@dataclass(frozen=True)
class Scenario:
    """One data-driven test scenario loaded from data/search_scenarios.yaml."""

    id: str
    query: str
    max_price: float
    limit: int
