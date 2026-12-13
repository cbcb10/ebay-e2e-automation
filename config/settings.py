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

import copy
import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
CONFIG_PATH: Path = Path(__file__).with_name("config.yaml")
DOTENV_PATH: Path = PROJECT_ROOT / ".env"
PROFILE_ENV_VAR: str = "TEST_PROFILE"
DEFAULT_PROFILE: str = "local"
USERNAME_ENV_VAR: str = "EBAY_USERNAME"
PASSWORD_ENV_VAR: str = "EBAY_PASSWORD"
SUPPORTED_BROWSERS: frozenset[str] = frozenset({"chromium", "firefox", "webkit"})
AUTH_MODE_GUEST: str = "guest"
AUTH_MODE_LOGIN: str = "login"
SUPPORTED_AUTH_MODES: frozenset[str] = frozenset({AUTH_MODE_GUEST, AUTH_MODE_LOGIN})
CONNECTION_LAUNCH: str = "launch"
CONNECTION_CDP: str = "cdp"
SUPPORTED_CONNECTIONS: frozenset[str] = frozenset({CONNECTION_LAUNCH, CONNECTION_CDP})
TRUE_VALUES: frozenset[str] = frozenset({"1", "true", "yes", "on"})
CURRENCY_CODE_PATTERN: re.Pattern[str] = re.compile(r"^[A-Z]{3}$")
CURRENCY_MISMATCH_HINT: str = "Set EBAY_CURRENCY (or 'currency' in config.yaml) to the currency eBay displays."
NO_LIMIT_VALUES: frozenset[str] = frozenset({"", "none", "null"})


def _to_bool(value: str) -> bool:
    """Convert an env-var string to bool ('1', 'true', 'yes', 'on' -> True)."""
    return value.strip().lower() in TRUE_VALUES


def _to_currency(value: str) -> str:
    """Normalize a currency code ('ils ' -> 'ILS')."""
    return value.strip().upper()


def _to_optional_int(value: Any) -> int | None:
    """Convert a YAML / env value to int, or None for null, '', 'none' or 'null' (= no limit)."""
    if value is None or (isinstance(value, str) and value.strip().lower() in NO_LIMIT_VALUES):
        return None
    return int(value)


# env var -> (path inside the merged YAML dict, converter)
ENV_OVERRIDES: dict[str, tuple[tuple[str, ...], Callable[[str], Any]]] = {
    "EBAY_BASE_URL": (("base_url",), str),
    "EBAY_BROWSER": (("browser",), str),
    "EBAY_CONNECTION": (("connection",), str),
    "EBAY_CDP_URL": (("cdp_url",), str),
    "EBAY_HEADLESS": (("headless",), _to_bool),
    "EBAY_SLOW_MO_MS": (("slow_mo_ms",), int),
    "EBAY_DEFAULT_TIMEOUT_MS": (("timeouts", "default_ms"), int),
    "EBAY_NAVIGATION_TIMEOUT_MS": (("timeouts", "navigation_ms"), int),
    "EBAY_INTERSTITIAL_MS": (("timeouts", "interstitial_ms"), int),
    "EBAY_AUTH_MODE": (("auth_mode",), str),
    "EBAY_RANDOM_SEED": (("random_seed",), int),
    "EBAY_LOCALE": (("locale",), str),
    "EBAY_CURRENCY": (("currency",), _to_currency),
    "EBAY_MAX_SEARCH_PAGES": (("max_search_pages",), _to_optional_int),
}
# Env vars whose empty value is meaningful ('' = no limit) instead of "not set".
EMPTY_MEANS_NONE_ENV_VARS: frozenset[str] = frozenset({"EBAY_MAX_SEARCH_PAGES"})


@dataclass(frozen=True)
class Settings:
    """Immutable runtime configuration for a test session."""

    base_url: str
    browser: str
    connection: str
    cdp_url: str
    headless: bool
    slow_mo_ms: int
    default_timeout_ms: int
    navigation_timeout_ms: int
    interstitial_timeout_ms: int
    auth_mode: str
    random_seed: int | None
    viewport_width: int
    viewport_height: int
    locale: str
    currency: str
    max_search_pages: int | None
    screenshots_dir: Path
    traces_dir: Path
    logs_dir: Path
    profile: str
    username: str | None = None
    password: str | None = None

    @property
    def is_login_mode(self) -> bool:
        """Return True when the session should authenticate with credentials."""
        return self.auth_mode == AUTH_MODE_LOGIN

    @property
    def is_cdp_connection(self) -> bool:
        """Return True when Playwright should attach to a running Chrome instead of launching one."""
        return self.connection == CONNECTION_CDP

    def __repr__(self) -> str:
        """Hide the password when settings are printed or logged."""
        masked = "***" if self.password else None
        return (
            f"Settings(profile={self.profile!r}, base_url={self.base_url!r}, browser={self.browser!r}, "
            f"connection={self.connection!r}, headless={self.headless}, auth_mode={self.auth_mode!r}, "
            f"currency={self.currency!r}, max_search_pages={self.max_search_pages!r}, "
            f"username={self.username!r}, password={masked!r})"
        )


def load_settings(config_path: Path = CONFIG_PATH, profile: str | None = None) -> Settings:
    """Build Settings from YAML defaults, the selected profile and env overrides."""
    load_dotenv(DOTENV_PATH, override=False)
    raw_config = _read_yaml(config_path)
    profile_name = profile or os.getenv(PROFILE_ENV_VAR, DEFAULT_PROFILE)

    profiles: dict[str, Any] = raw_config.get("profiles", {})
    if profile_name not in profiles:
        raise ValueError(f"Unknown profile '{profile_name}'. Available: {sorted(profiles)}")

    merged = _deep_merge(raw_config.get("defaults", {}), profiles[profile_name] or {})
    merged = _apply_env_overrides(merged)
    settings = _build_settings(merged, profile_name)
    _validate(settings)
    return settings


def _read_yaml(path: Path) -> dict[str, Any]:
    """Read a YAML file and return its content as a dict."""
    with path.open(encoding="utf-8") as file:
        return yaml.safe_load(file) or {}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge ``override`` into a copy of ``base``."""
    result = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _apply_env_overrides(raw: dict[str, Any]) -> dict[str, Any]:
    """Override config values from EBAY_* env vars (e.g. EBAY_HEADLESS, EBAY_BROWSER)."""
    result = copy.deepcopy(raw)
    for env_var, (path, convert) in ENV_OVERRIDES.items():
        value = os.getenv(env_var)
        if value is None or (value == "" and env_var not in EMPTY_MEANS_NONE_ENV_VARS):
            continue
        target = result
        for key in path[:-1]:
            target = target.setdefault(key, {})
        target[path[-1]] = convert(value)
    return result


def _build_settings(raw: dict[str, Any], profile_name: str) -> Settings:
    """Map the merged config dict onto the Settings dataclass."""
    return Settings(
        base_url=str(raw["base_url"]).rstrip("/"),
        browser=str(raw["browser"]),
        connection=str(raw["connection"]),
        cdp_url=str(raw["cdp_url"]),
        headless=bool(raw["headless"]),
        slow_mo_ms=int(raw["slow_mo_ms"]),
        default_timeout_ms=int(raw["timeouts"]["default_ms"]),
        navigation_timeout_ms=int(raw["timeouts"]["navigation_ms"]),
        interstitial_timeout_ms=int(raw["timeouts"]["interstitial_ms"]),
        auth_mode=str(raw["auth_mode"]),
        random_seed=None if raw["random_seed"] is None else int(raw["random_seed"]),
        viewport_width=int(raw["viewport"]["width"]),
        viewport_height=int(raw["viewport"]["height"]),
        locale=str(raw["locale"]),
        currency=_to_currency(str(raw["currency"])),
        max_search_pages=_to_optional_int(raw.get("max_search_pages")),
        screenshots_dir=PROJECT_ROOT / raw["screenshots_dir"],
        traces_dir=PROJECT_ROOT / raw["traces_dir"],
        logs_dir=PROJECT_ROOT / raw["logs_dir"],
        profile=profile_name,
        username=os.getenv(USERNAME_ENV_VAR) or None,
        password=os.getenv(PASSWORD_ENV_VAR) or None,
    )


def _validate(settings: Settings) -> None:
    """Fail fast on invalid configuration values."""
    if settings.browser not in SUPPORTED_BROWSERS:
        raise ValueError(f"Unsupported browser '{settings.browser}'. Use one of {sorted(SUPPORTED_BROWSERS)}")
    if settings.auth_mode not in SUPPORTED_AUTH_MODES:
        raise ValueError(f"Unsupported auth_mode '{settings.auth_mode}'. Use one of {sorted(SUPPORTED_AUTH_MODES)}")
    if settings.connection not in SUPPORTED_CONNECTIONS:
        raise ValueError(f"Unsupported connection '{settings.connection}'. Use one of {sorted(SUPPORTED_CONNECTIONS)}")
    if settings.is_cdp_connection and settings.browser != "chromium":
        raise ValueError("connection 'cdp' is only supported with browser 'chromium'")
    if not CURRENCY_CODE_PATTERN.match(settings.currency):
        raise ValueError(f"Invalid currency '{settings.currency}'. Use a 3-letter ISO code such as ILS or USD")
    if min(settings.default_timeout_ms, settings.navigation_timeout_ms, settings.interstitial_timeout_ms) <= 0:
        raise ValueError("Timeouts must be positive")
    if settings.max_search_pages is not None and settings.max_search_pages < 1:
        raise ValueError(
            f"Invalid max_search_pages {settings.max_search_pages}. Use a positive number, or null / 'none' for no cap"
        )
