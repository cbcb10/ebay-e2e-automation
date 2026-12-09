"""Runtime settings loader.

Responsible for:
    Loading ``config/config.yaml``, applying the profile selected by the
    ``TEST_PROFILE`` env var, applying env-var overrides, and exposing the
    result as an immutable, typed ``Settings`` object. Credentials are read
    ONLY from env vars (``EBAY_USERNAME`` / ``EBAY_PASSWORD``, optionally via
    a local, git-ignored ``.env`` file).

Must NOT:
    Touch the browser, know about eBay pages, or contain test data.

Uses layers:
    None inside the project (external libs only: PyYAML, python-dotenv).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

CONFIG_PATH: Path = Path(__file__).with_name("config.yaml")
PROFILE_ENV_VAR: str = "TEST_PROFILE"
DEFAULT_PROFILE: str = "local"


@dataclass(frozen=True)
class Settings:
    """Immutable runtime configuration for a test session."""

    base_url: str
    browser: str
    headless: bool
    slow_mo_ms: int
    default_timeout_ms: int
    navigation_timeout_ms: int
    auth_mode: str
    random_seed: int
    viewport_width: int
    viewport_height: int
    locale: str
    screenshots_dir: Path
    traces_dir: Path
    logs_dir: Path
    profile: str
    username: str | None = None
    password: str | None = None

    @property
    def is_login_mode(self) -> bool:
        """Return True when the session should authenticate with credentials."""
        raise NotImplementedError


def load_settings(config_path: Path = CONFIG_PATH, profile: str | None = None) -> Settings:
    """Build Settings from YAML defaults, the selected profile and env overrides."""
    raise NotImplementedError


def _read_yaml(path: Path) -> dict[str, Any]:
    """Read a YAML file and return its content as a dict."""
    raise NotImplementedError


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge ``override`` into a copy of ``base``."""
    raise NotImplementedError


def _apply_env_overrides(raw: dict[str, Any]) -> dict[str, Any]:
    """Override config values from EBAY_* env vars (e.g. EBAY_HEADLESS, EBAY_BROWSER)."""
    raise NotImplementedError
