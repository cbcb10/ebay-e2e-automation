"""Random option selector.

Responsible for:
    Choosing one value at random from a list of AVAILABLE options, with an
    optional seeded generator so a run can be reproduced.

Must NOT:
    Filter out unavailable options (the caller passes only enabled ones) or
    know about eBay / the browser.

Uses layers:
    None inside the project (standard library ``random`` only).
"""
from __future__ import annotations

import random
from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def pick_random(options: Sequence[T], rng: random.Random | None = None) -> T:
    """Return one random element of ``options``; raise ValueError if it is empty.

    Pass a seeded ``random.Random`` to make a sequence of picks reproducible (one generator per
    item, so its variants are independent picks); ``rng=None`` uses a fresh, unseeded generator.
    """
    if not options:
        raise ValueError("Cannot pick from an empty list of options")
    return (rng or random.Random()).choice(options)
