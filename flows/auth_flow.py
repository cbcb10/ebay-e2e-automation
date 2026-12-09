"""Authentication flow (core function #1).

Responsible for:
    Deciding guest vs. login mode from Settings. Guest mode is a no-op
    (eBay supports a guest cart). Login mode signs in through LoginPage with
    the env credentials carried by Settings.

Must NOT:
    Hold raw locators, read env vars directly, or solve captchas.

Uses layers:
    pages (LoginPage); utils (logger); config.Settings.
"""
from __future__ import annotations

import allure
from playwright.sync_api import Page

from config.settings import Settings
from pages.login_page import LoginPage
from utils.logger import get_logger
from utils.models import AuthError

log = get_logger("AuthFlow")


class AuthFlow:
    """Business action: make sure the session is in the configured auth state."""

    def __init__(self, page: Page, settings: Settings) -> None:
        """Store the page and settings used for authentication."""
        self.page = page
        self.settings = settings

    @allure.step("Authenticate (guest or login)")
    def login_or_guest(self) -> None:
        """Continue as guest, or sign in with env credentials when auth_mode == 'login'."""
        if not self.settings.is_login_mode:
            log.info("Auth mode: guest (no sign-in, guest cart)")
            return

        if not (self.settings.username and self.settings.password):
            raise AuthError("auth_mode=login but EBAY_USERNAME / EBAY_PASSWORD are not set")

        log.info("Auth mode: login as %s", self.settings.username)
        login_page = LoginPage(self.page, self.settings)
        login_page.open_login()
        login_page.login(self.settings.username, self.settings.password)
        if not login_page.is_logged_in():
            login_page.screenshot("login_failed")
            raise AuthError("Sign-in did not complete (wrong credentials, 2FA or bot check)")
        log.info("Signed in successfully")
