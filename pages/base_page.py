"""Base Page Object.

Responsible for:
    Shared, page-agnostic UI actions used by every page object: navigation,
    explicit-wait click/fill, visibility waits, screenshots and captcha
    detection. All waits are explicit (Playwright auto-wait / expect) - no
    sleeps.

Must NOT:
    Contain business logic, page-specific locators, or assertions about
    test outcomes.

Uses layers:
    utils (models, screenshot, logger); config.Settings for timeouts/base URL.
"""
from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Locator, Page

from config.settings import Settings


class BasePage:
    """Parent class for all eBay page objects."""

    CAPTCHA_URL_MARKER: str = "splashui/captcha"
    CAPTCHA_TEXT_XPATH: str = "//*[contains(text(), 'Please verify yourself')]"

    def __init__(self, page: Page, settings: Settings) -> None:
        """Store the Playwright page and settings, and apply default timeouts."""
        raise NotImplementedError

    def open(self, url: str) -> None:
        """Navigate to an absolute or base-URL-relative URL and wait for DOM content."""
        raise NotImplementedError

    def click(self, locator: Locator) -> None:
        """Wait until the element is visible and enabled, then click it."""
        raise NotImplementedError

    def fill(self, locator: Locator, text: str) -> None:
        """Wait until the input is visible, clear it and type the given text."""
        raise NotImplementedError

    def wait_visible(self, locator: Locator, timeout_ms: int | None = None) -> Locator:
        """Wait until the element is visible and return it."""
        raise NotImplementedError

    def is_visible(self, locator: Locator, timeout_ms: int | None = None) -> bool:
        """Return True if the element becomes visible within the timeout, else False."""
        raise NotImplementedError

    def screenshot(self, name: str) -> Path:
        """Take a screenshot of the current page via utils.screenshot."""
        raise NotImplementedError

    def check_captcha(self) -> None:
        """Raise CaptchaDetectedError if the current page is a captcha / bot-check page."""
        raise NotImplementedError
