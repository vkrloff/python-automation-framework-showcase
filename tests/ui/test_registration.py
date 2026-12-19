"""Registering through the registration form.

The outcome is checked through the API, not through the success message, which disappears on its
own: the new account can log in and has the security question chosen in the form.
"""

import re
from http import HTTPStatus

import pytest
from playwright.sync_api import Page, expect
from pydantic import BaseModel, ConfigDict

from framework.api import AuthClient
from framework.data import RegisteredAccount, UserFactory
from framework.ui import RegisterField, RegisterPage

pytestmark = pytest.mark.ui

_VALID_PASSWORD = "Secret123!"  # noqa: S105 - not a credential, only the other half of a mismatch


@pytest.mark.smoke
def test_registration_creates_account(page: Page, auth_client: AuthClient) -> None:
    credentials = UserFactory.build()
    question = auth_client.list_security_questions()[0]
    register_page = RegisterPage(page).open()

    register_page.register(credentials, question.question, UserFactory.security_answer())

    # The app sends the user and then the security answer, and redirects after the second one.
    expect(page).to_have_url(re.compile(r"/#/login$"))
    login = auth_client.login_raw(credentials.to_login_request())
    assert login.status_code == HTTPStatus.OK, "the new account cannot log in"
    assert auth_client.security_question_of(credentials.email) == question


class InvalidInput(BaseModel):
    """Values typed into the form, and the error the `checked` field must then describe."""

    model_config = ConfigDict(frozen=True)

    entries: tuple[tuple[RegisterField, str], ...]
    checked: RegisterField
    message: str


def _invalid(field: RegisterField, value: str, message: str) -> InvalidInput:
    return InvalidInput(entries=((field, value),), checked=field, message=message)


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(_invalid("email", "", "Please provide an email address."), id="empty email"),
        pytest.param(
            _invalid("email", "not-an-email", "Email address is not valid."), id="invalid email"
        ),
        pytest.param(_invalid("password", "", "Please provide a password."), id="empty password"),
        pytest.param(
            _invalid("password", "abc", "Password must be 5-40 characters long."),
            id="short password",
        ),
        pytest.param(
            _invalid("repeat_password", "", "Please repeat your password."), id="empty repeat"
        ),
        pytest.param(
            InvalidInput(
                entries=(("password", _VALID_PASSWORD), ("repeat_password", f"{_VALID_PASSWORD}x")),
                checked="repeat_password",
                message="Passwords do not match",
            ),
            id="passwords differ",
        ),
        pytest.param(
            _invalid("security_answer", "", "Please provide an answer to your security question."),
            id="empty security answer",
        ),
    ],
)
def test_invalid_input_is_explained_and_blocks_registration(page: Page, case: InvalidInput) -> None:
    register_page = RegisterPage(page).open()

    for field, value in case.entries:
        register_page.enter(field, value)

    # The message is linked to its field, so it is checked as what a screen reader announces.
    expect(register_page.field(case.checked)).to_have_accessible_description(case.message)
    expect(register_page.register_button).to_be_disabled()


def test_registered_email_is_rejected(
    page: Page, auth_client: AuthClient, registered_user: RegisteredAccount
) -> None:
    taken = UserFactory.build(email=registered_user.credentials.email)
    question = auth_client.list_security_questions()[0]
    register_page = RegisterPage(page).open()

    register_page.register(taken, question.question, UserFactory.security_answer())

    # The alert element is always present, so its text is what shows the error.
    expect(register_page.error_message).to_have_text("Email must be unique")
    expect(page).to_have_url(re.compile(r"/#/register$"))
