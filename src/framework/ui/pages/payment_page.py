"""Checkout step 3: choose how to pay."""

import allure
from playwright.sync_api import Page

from framework.ui.components.table import row_with_cell
from framework.ui.pages.base_page import BasePage


class PaymentPage(BasePage):
    PATH = "/#/payment/shop"

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.heading = page.get_by_role("heading", name="My Payment Options")
        # The accessible name differs from the visible label "Continue".
        self._continue_button = page.get_by_role("button", name="Proceed to review")

    def select_card(self, masked_number: str) -> None:
        """Choose the saved card shown as `masked_number` (see `mask_card_number`)."""
        with allure.step(f"Choose the card {masked_number}"):
            row_with_cell(self.page, masked_number).get_by_role("radio").check()

    def proceed(self) -> None:
        with allure.step("Continue to the order summary"):
            self._continue_button.click()
