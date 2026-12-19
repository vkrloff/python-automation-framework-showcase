"""Checkout step 4: review the order and place it."""

from typing import Literal

import allure
from playwright.sync_api import Locator, Page

from framework.ui.components.table import row_with_cell
from framework.ui.pages.base_page import BasePage

type SummaryLine = Literal["Items", "Delivery", "Promotion", "Total Price"]


class OrderSummaryPage(BasePage):
    PATH = "/#/order-summary"

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        # The accessible name differs from the visible label "Place your order and pay".
        self.place_order_button = page.get_by_role("button", name="Complete your purchase")

    def amount(self, line: SummaryLine) -> Locator:
        """The amount cell of one line of the "Order Summary" table, e.g. `"0.50¤"`."""
        return row_with_cell(self.page, line).get_by_role("cell").last

    def place_order(self) -> None:
        with allure.step("Place the order"):
            self.place_order_button.click()
