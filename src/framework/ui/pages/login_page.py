"""Login form."""

import allure
from playwright.sync_api import Page

from framework.data import UserCredentials
from framework.ui.pages.base_page import BasePage


class LoginPage(BasePage):
    PATH = "/#/login"

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self._email_field = page.get_by_label("Text field for the login email")
        self._password_field = page.get_by_label("Text field for the login password")
        # exact: "Login with Passkey" would match too
        self._login_button = page.get_by_role("button", name="Login", exact=True)
        self.error_message = page.get_by_role("alert")

    def login(self, credentials: UserCredentials) -> None:
        with allure.step(f"Log in as {credentials.email}"):
            self._email_field.fill(credentials.email)
            self._password_field.fill(credentials.password.get_secret_value())
            self._login_button.click()
