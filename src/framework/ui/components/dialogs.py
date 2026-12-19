"""Dialogs opened on top of a page."""

import re
from typing import ClassVar

import allure
from playwright.sync_api import Locator, Page, Response

from framework.ui.formatting import CURRENCY_SIGN


class ReviewEntry:
    """One review in the product details dialog: author email, text and buttons."""

    def __init__(self, root: Locator) -> None:
        self.root = root
        self.edit_button = root.get_by_role("button", name="Edit Review")
        """Shown only on the signed-in user's own reviews."""


class ProductDetailsDialog:
    """Opened from a product card: image, name, description, price and reviews.

    The review form is there only for a signed-in user.
    """

    REVIEWS_BUTTON_NAME: ClassVar[re.Pattern[str]] = re.compile(r"^Reviews")
    """The expander reads "Reviews (<count>)". The count is not matched: reviews pile up across
    runs and parallel tests."""

    def __init__(self, page: Page) -> None:
        self.root = page.get_by_role("dialog")
        self.name = self.root.get_by_role("heading", level=1)
        self.price = self.root.get_by_role("paragraph").filter(
            has_text=re.compile(f"{re.escape(CURRENCY_SIGN)}$")
        )
        self._review_field = self.root.get_by_role("textbox", name="Text field to review a product")
        self.send_review_button = self.root.get_by_role("button", name="Send the review")
        self._reviews_button = self.root.get_by_role("button", name=self.REVIEWS_BUTTON_NAME)
        self._close_button = self.root.get_by_role("button", name="Close Dialog")

    def post_review(self, text: str) -> None:
        """Write a review and send it; returns once the server has stored it."""
        with allure.step("Write a review"):
            self._review_field.fill(text)
            with self.root.page.expect_response(_is_review_post):
                self.send_review_button.click()

    def show_reviews(self) -> None:
        """Expand the reviews panel, which is collapsed when the dialog opens."""
        with allure.step("Show the reviews"):
            self._reviews_button.click()

    def review(self, text: str) -> ReviewEntry:
        """The review whose text contains `text`."""
        return ReviewEntry(self.root.get_by_role("listitem").filter(has_text=text))

    def close(self) -> None:
        with allure.step("Close the product details"):
            self._close_button.click()


def _is_review_post(response: Response) -> bool:
    return response.url.endswith("/reviews") and response.request.method == "PUT"
