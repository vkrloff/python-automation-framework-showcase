"""Logging in through the login form (the only tests that use it; others sign in via the API)."""

import re

import pytest
from playwright.sync_api import Page, expect

from framework.data import RegisteredAccount, UserFactory
from framework.ui import LoginPage

pytestmark = pytest.mark.ui


@pytest.mark.smoke
def test_login_via_ui(page: Page, registered_user: RegisteredAccount) -> None:
    login_page = LoginPage(page).open()

    login_page.login(registered_user.credentials)

    expect(page).to_have_url(re.compile(r"/#/search$"))
    login_page.navbar.open_account_menu()
    expect(login_page.navbar.profile_menu_item).to_contain_text(registered_user.credentials.email)


def test_wrong_password_shows_error(page: Page, registered_user: RegisteredAccount) -> None:
    wrong_password = UserFactory.build(email=registered_user.credentials.email)
    login_page = LoginPage(page).open()

    login_page.login(wrong_password)

    expect(login_page.error_message).to_have_text("Invalid email or password.")
    expect(page).to_have_url(re.compile(r"/#/login$"))
