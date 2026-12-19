"""Checkout step 2: choose how fast the order is delivered."""

import allure
from playwright.sync_api import Page

from framework.ui.components.table import row_with_cell
from framework.ui.pages.base_page import BasePage


class DeliveryMethodPage(BasePage):
    PATH = "/#/delivery-method"

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.heading = page.get_by_role("heading", name="Choose a delivery speed")
        # The accessible name differs from the visible label "Continue".
        self._continue_button = page.get_by_role(
            "button", name="Proceed to delivery method selection"
        )

    def select(self, method_name: str) -> None:
        """Choose the delivery method called exactly `method_name` (e.g. "Fast Delivery")."""
        with allure.step(f"Choose {method_name}"):
            row_with_cell(self.page, method_name).get_by_role("radio").check()

    def proceed(self) -> None:
        with allure.step("Continue to payment"):
            self._continue_button.click()
