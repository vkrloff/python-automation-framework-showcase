"""UI fixtures: base URL from Settings, no onboarding popups, API-based sign-in, Allure evidence."""

from pathlib import Path

import allure
import pytest
from playwright.sync_api import BrowserContext, Page

from framework.api import AuthClient
from framework.config import Settings
from framework.data import RegisteredAccount
from framework.ui import sign_in, skip_onboarding


@pytest.fixture(scope="session")
def base_url(settings: Settings) -> str:
    """Overrides pytest-playwright's `--base-url`: the SUT address comes from Settings."""
    return settings.api_base_url


@pytest.fixture
def context(context: BrowserContext, base_url: str) -> BrowserContext:
    """pytest-playwright's per-test context, with welcome banner and cookie consent dismissed."""
    skip_onboarding(context, base_url)
    return context


@pytest.fixture
def authenticated_page(
    page: Page,
    context: BrowserContext,
    base_url: str,
    auth_client: AuthClient,
    registered_user: RegisteredAccount,
) -> Page:
    """A page signed in as a fresh user, set up through the API instead of the login form."""
    authentication = auth_client.login(registered_user.credentials.to_login_request())
    sign_in(context, base_url, authentication)
    return page


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    """Attach the screenshot and trace that pytest-playwright kept for a failed test.

    `--screenshot=only-on-failure --tracing=retain-on-failure` (pytest addopts) make the plugin keep
    them; it lists them on the teardown report, while the test's Allure result is still open.
    """
    if report.when != "teardown":
        return
    attachments = {
        "playwright_screenshot": ("screenshot", allure.attachment_type.PNG),
        "playwright_trace": ("Playwright trace", allure.attachment_type.ZIP),
    }
    for kind, path in report.user_properties:
        if kind in attachments:
            name, attachment_type = attachments[kind]
            allure.attach(Path(str(path)).read_bytes(), name=name, attachment_type=attachment_type)
