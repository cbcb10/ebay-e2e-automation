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

    SIGN_IN_URL: str = "https://signin.ebay.com/signin/"
    USERNAME_INPUT_SELECTOR: str = "input#userid"
    CONTINUE_BUTTON_SELECTOR: str = "button#signin-continue-btn"
    PASSWORD_INPUT_SELECTOR: str = "input#pass"
    SIGN_IN_BUTTON_SELECTOR: str = "button#sgnBt"
    SIGNED_IN_HEADER_SELECTOR: str = "#gh-ug, [data-testid='gh-ug']"
    SIGN_IN_LINK_XPATH: str = "//header//a[contains(@href,'signin.ebay.com')]"

    def open_login(self) -> None:
        """Navigate to the eBay sign-in page and wait for the username field."""
        self.open(self.SIGN_IN_URL)
        self.wait_visible(self.page.locator(self.USERNAME_INPUT_SELECTOR))

    def login(self, username: str, password: str) -> None:
        """Submit the given credentials through the two-step sign-in form."""
        self.fill(self.page.locator(self.USERNAME_INPUT_SELECTOR), username)
        self.click(self.page.locator(self.CONTINUE_BUTTON_SELECTOR))
        self.check_captcha()
        self.fill(self.page.locator(self.PASSWORD_INPUT_SELECTOR), password)
        self.click(self.page.locator(self.SIGN_IN_BUTTON_SELECTOR))
        self.page.wait_for_load_state("domcontentloaded")
        self.check_captcha()

    def is_logged_in(self) -> bool:
        """Return True if the header shows a signed-in user and no sign-in link."""
        has_user_menu = self.is_visible(self.page.locator(self.SIGNED_IN_HEADER_SELECTOR))
        has_sign_in_link = self.page.locator(f"xpath={self.SIGN_IN_LINK_XPATH}").count() > 0
        return has_user_menu and not has_sign_in_link
