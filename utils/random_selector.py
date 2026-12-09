"""Random option selector.

Responsible for:
    Choosing one value at random from a list of AVAILABLE options, with an
    optional seed so a run can be reproduced.

Must NOT:
    Filter out unavailable options (the caller passes only enabled ones) or
    know about eBay / the browser.

Uses layers:
    None inside the project (standard library ``random`` only).
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def pick_random(options: Sequence[T], seed: int | None = None) -> T:
    """Return one random element of ``options``; raise ValueError if it is empty."""
    raise NotImplementedError
