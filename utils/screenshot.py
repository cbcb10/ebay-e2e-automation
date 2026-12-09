"""Screenshot helper.

Responsible for:
    Saving a PNG of the current page to disk and attaching the same image to
    the running Allure step/test.

Must NOT:
    Decide WHEN to take screenshots (callers decide) or know about eBay.

Uses layers:
    None inside the project (external libs only: playwright, allure).
"""
from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Page

DEFAULT_SCREENSHOTS_DIR: Path = Path("reports/screenshots")


def take_screenshot(page: Page, name: str, directory: Path = DEFAULT_SCREENSHOTS_DIR) -> Path:
    """Save a full-page PNG, attach it to Allure and return the file path."""
    raise NotImplementedError


def _safe_file_name(name: str) -> str:
    """Convert an arbitrary label into a filesystem-safe, timestamped file name."""
    raise NotImplementedError
