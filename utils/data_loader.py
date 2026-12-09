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

import yaml

from utils.models import Scenario

DEFAULT_SCENARIOS_PATH: Path = Path(__file__).resolve().parent.parent / "data" / "search_scenarios.yaml"
SCENARIOS_KEY: str = "scenarios"
REQUIRED_FIELDS: tuple[str, ...] = ("id", "query", "max_price", "limit")


def load_scenarios(path: Path = DEFAULT_SCENARIOS_PATH) -> list[Scenario]:
    """Load and validate all scenarios from a YAML file."""
    with path.open(encoding="utf-8") as file:
        content = yaml.safe_load(file) or {}

    raw_scenarios = content.get(SCENARIOS_KEY)
    if not isinstance(raw_scenarios, list) or not raw_scenarios:
        raise ValueError(f"{path}: expected a non-empty '{SCENARIOS_KEY}' list")

    scenarios = [_to_scenario(raw) for raw in raw_scenarios]
    ids = [scenario.id for scenario in scenarios]
    duplicates = sorted({scenario_id for scenario_id in ids if ids.count(scenario_id) > 1})
    if duplicates:
        raise ValueError(f"{path}: duplicate scenario ids: {duplicates}")
    return scenarios


def _to_scenario(raw: dict[str, Any]) -> Scenario:
    """Validate one raw YAML mapping and build a Scenario from it."""
    missing = [field for field in REQUIRED_FIELDS if field not in raw]
    if missing:
        raise ValueError(f"Scenario {raw!r} is missing fields: {missing}")

    scenario = Scenario(
        id=str(raw["id"]),
        query=str(raw["query"]).strip(),
        max_price=float(raw["max_price"]),
        limit=int(raw["limit"]),
    )
    if not scenario.query:
        raise ValueError(f"Scenario '{scenario.id}': query must not be empty")
    if scenario.max_price <= 0:
        raise ValueError(f"Scenario '{scenario.id}': max_price must be > 0")
    if scenario.limit <= 0:
        raise ValueError(f"Scenario '{scenario.id}': limit must be > 0")
    return scenario
