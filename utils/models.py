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


@dataclass(frozen=True)
class Money:
    """A monetary amount with its currency code (e.g. USD, ILS)."""

    amount: Decimal
    currency: str

    def __le__(self, other: Money) -> bool:
        """Compare two amounts of the same currency."""
        raise NotImplementedError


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


class CaptchaDetectedError(RuntimeError):
    """Raised when eBay serves a captcha / bot-check page."""


class ItemUnavailableError(RuntimeError):
    """Raised when an item cannot be added to the cart (ended, out of stock, no cart button)."""


class PriceParseError(ValueError):
    """Raised when a price string cannot be parsed into Money."""
