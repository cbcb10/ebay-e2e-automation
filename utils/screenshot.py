"""Screenshot helper.

Responsible for:
    Saving a PNG of the current page to disk and attaching the same image to
    the running Allure step/test, with optional masking of elements (covered
    by a solid box) so private data never ends up in an image.

Must NOT:
    Decide WHEN to take screenshots or WHAT to mask (callers decide), or know
    about eBay.

Uses layers:
    None inside the project (external libs only: playwright, allure).
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

import allure
from playwright.sync_api import Locator, Page

DEFAULT_SCREENSHOTS_DIR: Path = Path("reports/screenshots")
TIMESTAMP_FORMAT: str = "%Y%m%d_%H%M%S_%f"
UNSAFE_CHARS_PATTERN: re.Pattern[str] = re.compile(r"[^A-Za-z0-9_-]+")
MAX_NAME_LENGTH: int = 80


def take_screenshot(
    page: Page,
    name: str,
    directory: Path = DEFAULT_SCREENSHOTS_DIR,
    full_page: bool = False,
    mask_selectors: Sequence[str] = (),
    timeout_ms: float | None = None,
) -> Path:
    """Save a PNG of the page (elements matching ``mask_selectors`` covered), attach it to Allure, return the path.

    ``timeout_ms`` bounds the capture (None = the page's default timeout).
    """
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{_safe_file_name(name)}.png"
    page.screenshot(path=str(path), full_page=full_page, mask=mask_locators(page, mask_selectors), timeout=timeout_ms)
    allure.attach.file(str(path), name=name, attachment_type=allure.attachment_type.PNG)
    return path


def mask_locators(page: Page, selectors: Sequence[str]) -> list[Locator]:
    """Return the locators for Playwright's screenshot ``mask`` option (selectors matching nothing are harmless)."""
    return [page.locator(selector) for selector in selectors]


def safe_name(name: str, fallback: str = "file") -> str:
    """Convert an arbitrary label (e.g. a parametrized test name) into a filesystem-safe name."""
    return UNSAFE_CHARS_PATTERN.sub("_", name).strip("_")[:MAX_NAME_LENGTH] or fallback


def _safe_file_name(name: str) -> str:
    """Return a filesystem-safe, timestamped file name for a screenshot."""
    return f"{datetime.now().strftime(TIMESTAMP_FORMAT)}_{safe_name(name, fallback='screenshot')}"
