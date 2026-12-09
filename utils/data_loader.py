"""Test-data loader.

Responsible for:
    Reading ``data/search_scenarios.yaml`` and converting each entry into a
    validated ``Scenario`` (required fields present, max_price > 0, limit > 0,
    unique ids).

Must NOT:
    Hold test data itself or know about the browser / eBay pages.

Uses layers:
    utils.models (Scenario).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from utils.models import Scenario

DEFAULT_SCENARIOS_PATH: Path = Path(__file__).resolve().parent.parent / "data" / "search_scenarios.yaml"


def load_scenarios(path: Path = DEFAULT_SCENARIOS_PATH) -> list[Scenario]:
    """Load and validate all scenarios from a YAML file."""
    raise NotImplementedError


def _to_scenario(raw: dict[str, Any]) -> Scenario:
    """Validate one raw YAML mapping and build a Scenario from it."""
    raise NotImplementedError
