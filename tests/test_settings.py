"""Unit tests for config.settings (offline, no browser).

Responsible for:
    Verifying env-var overrides (interstitial timeout, currency,
    max_search_pages) and the currency / max_search_pages validation of
    load_settings.

Must NOT:
    Open a browser or hit the network.

Uses layers:
    config (load_settings).
"""
from __future__ import annotations

from pathlib import Path

import pytest

from config import settings as settings_module
from config.settings import ENV_OVERRIDES, PASSWORD_ENV_VAR, PROFILE_ENV_VAR, USERNAME_ENV_VAR, load_settings

PROFILE: str = "ci"


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Ignore the developer's .env file and shell EBAY_* variables, so only the test's own env vars count."""
    monkeypatch.setattr(settings_module, "DOTENV_PATH", tmp_path / ".env")
    for name in (*ENV_OVERRIDES, PROFILE_ENV_VAR, USERNAME_ENV_VAR, PASSWORD_ENV_VAR):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.unit
def test_interstitial_timeout_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    """EBAY_INTERSTITIAL_MS overrides timeouts.interstitial_ms."""
    monkeypatch.setenv("EBAY_INTERSTITIAL_MS", "4321")
    assert load_settings(profile=PROFILE).interstitial_timeout_ms == 4321


@pytest.mark.unit
def test_currency_env_override_is_normalized(monkeypatch: pytest.MonkeyPatch) -> None:
    """EBAY_CURRENCY overrides the configured currency and is upper-cased."""
    monkeypatch.setenv("EBAY_CURRENCY", " usd ")
    assert load_settings(profile=PROFILE).currency == "USD"


@pytest.mark.unit
def test_invalid_currency_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    """A currency that is not a 3-letter ISO code fails fast."""
    monkeypatch.setenv("EBAY_CURRENCY", "dollars")
    with pytest.raises(ValueError, match="Invalid currency"):
        load_settings(profile=PROFILE)


@pytest.mark.unit
def test_max_search_pages_defaults_to_no_cap() -> None:
    """config.yaml ships max_search_pages: null -> no cap."""
    assert load_settings(profile=PROFILE).max_search_pages is None


@pytest.mark.unit
def test_max_search_pages_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    """EBAY_MAX_SEARCH_PAGES sets the cap."""
    monkeypatch.setenv("EBAY_MAX_SEARCH_PAGES", "7")
    assert load_settings(profile=PROFILE).max_search_pages == 7


@pytest.mark.unit
@pytest.mark.parametrize("value", ["", "none", " None ", "null"])
def test_max_search_pages_env_empty_or_none_means_no_cap(monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
                                                         value: str) -> None:
    """An empty / 'none' / 'null' EBAY_MAX_SEARCH_PAGES clears a cap set in config.yaml."""
    config_path = tmp_path / "config.yaml"
    config_path.write_text(settings_module.CONFIG_PATH.read_text(encoding="utf-8").replace(
        "max_search_pages: null", "max_search_pages: 4"), encoding="utf-8")
    assert load_settings(config_path=config_path, profile=PROFILE).max_search_pages == 4
    monkeypatch.setenv("EBAY_MAX_SEARCH_PAGES", value)
    assert load_settings(config_path=config_path, profile=PROFILE).max_search_pages is None


@pytest.mark.unit
@pytest.mark.parametrize("value", ["0", "-2"])
def test_non_positive_max_search_pages_is_rejected(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    """A cap below 1 fails fast (use null / 'none' for no cap)."""
    monkeypatch.setenv("EBAY_MAX_SEARCH_PAGES", value)
    with pytest.raises(ValueError, match="Invalid max_search_pages"):
        load_settings(profile=PROFILE)
