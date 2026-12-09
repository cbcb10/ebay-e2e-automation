"""Authentication flow (core function #1).

Responsible for:
    Deciding guest vs. login mode from Settings. Guest mode is a no-op
    (eBay supports a guest cart). Login mode reads env credentials from
    Settings and signs in through LoginPage; missing credentials -> the test
    is skipped with a clear reason.

Must NOT:
    Hold raw locators or solve captchas.

Uses layers:
    pages (LoginPage); utils (logger, models); config.Settings.
"""
from __future__ import annotations

import allure
from playwright.sync_api import Page

from config.settings import Settings


class AuthFlow:
    """Business action: make sure the session is in the configured auth state."""

    def __init__(self, page: Page, settings: Settings) -> None:
        """Store the page and settings used for authentication."""
        raise NotImplementedError

    @allure.step("Authenticate (guest or login)")
    def login_or_guest(self) -> None:
        """Continue as guest, or sign in with env credentials when auth_mode == 'login'."""
        raise NotImplementedError
