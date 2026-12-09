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

import re
from datetime import datetime
from pathlib import Path

import allure
from playwright.sync_api import Page

DEFAULT_SCREENSHOTS_DIR: Path = Path("reports/screenshots")
TIMESTAMP_FORMAT: str = "%Y%m%d_%H%M%S_%f"
UNSAFE_CHARS_PATTERN: re.Pattern[str] = re.compile(r"[^A-Za-z0-9_-]+")
MAX_NAME_LENGTH: int = 80


def take_screenshot(
    page: Page,
    name: str,
    directory: Path = DEFAULT_SCREENSHOTS_DIR,
    full_page: bool = False,
) -> Path:
    """Save a PNG of the page, attach it to Allure and return the file path."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{_safe_file_name(name)}.png"
    page.screenshot(path=str(path), full_page=full_page)
    allure.attach.file(str(path), name=name, attachment_type=allure.attachment_type.PNG)
    return path


def _safe_file_name(name: str) -> str:
    """Convert an arbitrary label into a filesystem-safe, timestamped file name."""
    slug = UNSAFE_CHARS_PATTERN.sub("_", name).strip("_")[:MAX_NAME_LENGTH] or "screenshot"
    return f"{datetime.now().strftime(TIMESTAMP_FORMAT)}_{slug}"
