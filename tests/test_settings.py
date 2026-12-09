"""Unit tests for config.settings (offline, no browser).

Responsible for:
    Verifying env-var overrides (interstitial timeout, currency) and the
    currency validation of load_settings.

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
