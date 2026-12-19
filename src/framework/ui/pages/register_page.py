"""Registration form."""

from collections.abc import Mapping
from typing import Literal, Self
from urllib.parse import urlsplit

import allure
from playwright.sync_api import Locator, Page, Response

from framework.data import UserCredentials
from framework.ui.pages.base_page import BasePage

type RegisterField = Literal["email", "password", "repeat_password", "security_answer"]

_FIELD_NAMES: Mapping[RegisterField, str] = {
    "email": "Email address field",
    "password": "Field for the password",
    "repeat_password": "Field to confirm the password",
    "security_answer": "Field for the answer to the security question",
}


class RegisterPage(BasePage):
    PATH = "/#/register"

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self._security_question = page.get_by_role(
            "combobox", name="Selection list for the security question"
        )
        # The accessible name differs from the visible label "Register".
        self.register_button = page.get_by_role(
            "button", name="Button to complete the registration"
        )
        self.error_message = page.get_by_role("alert")
        """Server-side errors. The element is always there, empty when there is no error."""

    def open(self) -> Self:
        """Open the form and wait until its security questions have loaded.

        They come from the API after the page has rendered, and the select does not open while it
        has no options: a click before they arrive does nothing.
        """
        with self.page.expect_response(_is_security_questions) as questions:
            super().open()
        questions.value.finished()
        return self

    def field(self, name: RegisterField) -> Locator:
        """A text field of the form.

        Its validation message is its accessible description (linked with `aria-describedby`).
        """
        return self.page.get_by_role("textbox", name=_FIELD_NAMES[name], exact=True)

    def enter(self, name: RegisterField, value: str) -> None:
        """Type `value` into a field and leave it: the form shows a field's errors on blur."""
        # The value stays out of the step name: it can be a password.
        with allure.step(f"Fill in the {name} field"):
            field = self.field(name)
            field.fill(value)
            field.blur()

    def choose_security_question(self, question: str) -> None:
        with allure.step(f"Choose the security question {question!r}"):
            self._security_question.click()
            # The options load from the API into an animated overlay; the click waits for them.
            self.page.get_by_role("option", name=question, exact=True).click()

    def register(self, credentials: UserCredentials, security_question: str, answer: str) -> None:
        """Fill in the whole form and submit it."""
        password = credentials.password.get_secret_value()
        with allure.step(f"Register as {credentials.email}"):
            self.enter("email", credentials.email)
            self.enter("password", password)
            self.enter("repeat_password", password)
            self.choose_security_question(security_question)
            self.enter("security_answer", answer)
            self.register_button.click()


def _is_security_questions(response: Response) -> bool:
    # The SPA requests `/api/SecurityQuestions/`, with a trailing slash.
    path = urlsplit(response.url).path.rstrip("/")
    return path == "/api/SecurityQuestions" and response.request.method == "GET"
