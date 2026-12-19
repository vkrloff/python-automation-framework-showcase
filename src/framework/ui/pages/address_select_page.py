"""Checkout step 1: choose the delivery address."""

import allure
from playwright.sync_api import Page

from framework.ui.components.table import row_with_cell
from framework.ui.pages.base_page import BasePage


class AddressSelectPage(BasePage):
    PATH = "/#/address/select"

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.heading = page.get_by_role("heading", name="Select an address")
        self._continue_button = page.get_by_role("button", name="Continue", exact=True)

    def select(self, full_name: str) -> None:
        """Choose the saved address whose name is exactly `full_name`."""
        with allure.step(f"Choose the address of {full_name}"):
            row_with_cell(self.page, full_name).get_by_role("radio").check()

    def proceed(self) -> None:
        with allure.step("Continue to the delivery method"):
            self._continue_button.click()
