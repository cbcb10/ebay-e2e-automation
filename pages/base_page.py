"""Base Page Object.

Responsible for:
    Shared, page-agnostic UI actions used by every page object: navigation,
    explicit-wait click/fill, visibility waits, screenshots and bot-protection
    detection (captcha, eBay 403 "Error Page", "Checking your browser" /
    "Pardon Our Interruption" interstitial). All waits are explicit
    (Playwright auto-wait / wait_for / wait_for_function) - no sleeps.

Must NOT:
    Contain business logic, page-specific locators, or assertions about
    test outcomes. Must not know how the browser was started (launch vs. CDP).

Uses layers:
    utils (models, screenshot, logger); config.Settings for base URL/timeouts.
"""
from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Locator, Page
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from config.settings import Settings
from utils.logger import get_logger
from utils.models import CaptchaDetectedError
from utils.screenshot import take_screenshot

SHORT_WAIT_MS: int = 3000
# Visible-text XPaths must skip <script>/<style>: eBay embeds page state as JSON that contains
# phrases like "Out of stock" or "You don't have any items in your cart".
VISIBLE_ELEMENT_XPATH: str = "//*[not(self::script or self::style)]"
# Elements that show the buyer's delivery location (country + postal code). They are covered in every
# screenshot: the header "ship to" button, and the item page's "Delivery: ... to <postal code>" row.
PRIVATE_INFO_SELECTORS: tuple[str, ...] = (".gh-ship-to", ".ux-labels-values--deliverto")


class BasePage:
    """Parent class for all eBay page objects."""

    CAPTCHA_URL_MARKERS: tuple[str, ...] = ("splashui/captcha", "/captcha", "splashui/challenge")
    BLOCK_PAGE_TITLES: tuple[str, ...] = ("Error Page | eBay", "Security Measure", "Access Denied")
    INTERSTITIAL_TITLE: str = "Pardon Our Interruption"
    INTERSTITIAL_TEXT: str = "Checking your browser before you access eBay"
    INTERSTITIAL_TEXT_XPATH: str = f"{VISIBLE_ELEMENT_XPATH}[contains(text(), '{INTERSTITIAL_TEXT}')]"
    CAPTCHA_TEXT_XPATH: str = (
        f"{VISIBLE_ELEMENT_XPATH}[contains(text(), 'Please verify yourself') or contains(text(), 'verify you are a human')]"
    )
    INTERSTITIAL_GONE_JS: str = (
        "([title, text]) => !document.title.includes(title) && !document.body.innerText.includes(text)"
    )

    def __init__(self, page: Page, settings: Settings) -> None:
        """Store the Playwright page and settings."""
        self.page = page
        self.settings = settings
        self.log = get_logger(type(self).__name__)

    def open(self, url: str) -> None:
        """Navigate to an absolute or base-URL-relative URL, then run the bot-protection check."""
        full_url = url if url.startswith("http") else f"{self.settings.base_url}{url}"
        self.log.debug("Opening %s", full_url)
        self.page.goto(full_url, wait_until="domcontentloaded")
        self.check_captcha()

    def click(self, locator: Locator, expect_navigation: bool = True) -> None:
        """Wait until the element is visible, scroll to it and click it (Playwright auto-waits for enabled/stable).

        ``expect_navigation=False`` is for in-page widgets (dropdowns): it stops Playwright from waiting on
        unrelated background navigations that eBay item pages schedule while still loading.
        """
        locator.wait_for(state="visible")
        locator.scroll_into_view_if_needed()
        locator.click(no_wait_after=not expect_navigation)

    def fill(self, locator: Locator, text: str) -> None:
        """Wait until the input is visible, clear it and type the given text."""
        locator.wait_for(state="visible")
        locator.fill(text)

    def wait_visible(self, locator: Locator, timeout_ms: int | None = None) -> Locator:
        """Wait until the element is visible and return it."""
        locator.wait_for(state="visible", timeout=timeout_ms)
        return locator

    def is_visible(self, locator: Locator, timeout_ms: int = SHORT_WAIT_MS) -> bool:
        """Return True if the element becomes visible within the timeout, else False."""
        try:
            locator.first.wait_for(state="visible", timeout=timeout_ms)
            return True
        except PlaywrightTimeoutError:
            return False

    def screenshot(self, name: str, timeout_ms: float | None = None) -> Path:
        """Take a screenshot of the current page via utils.screenshot, with the delivery location masked.

        ``timeout_ms`` bounds the capture (None = the page's default timeout).
        """
        return take_screenshot(
            self.page, name, directory=self.settings.screenshots_dir, mask_selectors=PRIVATE_INFO_SELECTORS,
            timeout_ms=timeout_ms,
        )

    def check_captcha(self) -> None:
        """Raise CaptchaDetectedError if the current page is a captcha / bot-protection page.

        eBay's "Checking your browser" interstitial redirects by itself, so it is
        given one bounded explicit wait before being treated as a block.
        """
        if self._is_interstitial():
            self.log.info("Bot-check interstitial shown, waiting up to %d ms for redirect",
                          self.settings.interstitial_timeout_ms)
            try:
                self.page.wait_for_function(
                    self.INTERSTITIAL_GONE_JS,
                    arg=[self.INTERSTITIAL_TITLE, self.INTERSTITIAL_TEXT],
                    timeout=self.settings.interstitial_timeout_ms,
                )
                self.page.wait_for_load_state("domcontentloaded")
            except PlaywrightTimeoutError:
                self._raise_blocked("'Checking your browser' interstitial did not redirect")

        reason = self._block_reason()
        if reason:
            self._raise_blocked(reason)

    def _is_interstitial(self) -> bool:
        """Return True if eBay's self-redirecting bot-check page is shown."""
        return self.INTERSTITIAL_TITLE in self._safe_title() or self.page.locator(
            f"xpath={self.INTERSTITIAL_TEXT_XPATH}"
        ).count() > 0

    def _block_reason(self) -> str | None:
        """Return a human-readable reason if the page is a captcha / block page, else None."""
        url = self.page.url
        if any(marker in url for marker in self.CAPTCHA_URL_MARKERS):
            return f"captcha URL ({url})"
        title = self._safe_title()
        if any(block_title in title for block_title in self.BLOCK_PAGE_TITLES):
            return f"block page titled '{title}' (eBay bot protection, typically HTTP 403)"
        if self.page.locator(f"xpath={self.CAPTCHA_TEXT_XPATH}").count() > 0:
            return "captcha challenge text on page"
        return None

    def _safe_title(self) -> str:
        """Return the page title, or '' if the page is mid-navigation."""
        try:
            return self.page.title()
        except PlaywrightError:
            return ""

    def _raise_blocked(self, reason: str) -> None:
        """Screenshot the block page and raise CaptchaDetectedError with a clear message."""
        self.screenshot("bot_protection_block")
        message = (
            f"eBay bot protection blocked the run: {reason}. URL: {self.page.url}. "
            "Not solved by design - see README 'Bot protection' (use the 'attach' profile)."
        )
        self.log.error(message)
        raise CaptchaDetectedError(message)
