"""eBay Sign-in Page object.

Responsible for:
    Locators and the single sign-in action (username -> continue -> password
    -> sign in), plus detecting whether the user is signed in.

Must NOT:
    Read credentials from env/config (the flow passes them in), choose
    guest vs. login mode, or attempt to solve captchas.

Uses layers:
    pages.base_page (BasePage).
"""
from __future__ import annotations

from pages.base_page import BasePage


class LoginPage(BasePage):
    """The eBay sign-in page."""

    SIGN_IN_PATH: str = "/signin/"
    USERNAME_INPUT_SELECTOR: str = "input#userid"
    CONTINUE_BUTTON_SELECTOR: str = "button#signin-continue-btn"
    PASSWORD_INPUT_SELECTOR: str = "input#pass"
    SIGN_IN_BUTTON_SELECTOR: str = "button#sgnBt"

    def open_login(self) -> None:
        """Navigate to the eBay sign-in page."""
        raise NotImplementedError

    def login(self, username: str, password: str) -> None:
        """Submit the given credentials through the two-step sign-in form."""
        raise NotImplementedError

    def is_logged_in(self) -> bool:
        """Return True if the header shows a signed-in user."""
        raise NotImplementedError
