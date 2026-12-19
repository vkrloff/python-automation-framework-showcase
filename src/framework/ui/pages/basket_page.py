"""The basket: the signed-in user's, or the guest basket kept in the browser."""

import re

import allure
from playwright.sync_api import Locator, Page

from framework.ui.components.table import row_with_cell
from framework.ui.pages.base_page import BasePage


class BasketPage(BasePage):
    PATH = "/#/basket"

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.heading = page.get_by_role("heading", level=1)
        """Reads "Your Basket (<email>)", or "Your Basket (anonymous)" for a guest."""
        self.total_price = page.get_by_text(re.compile(r"^Total Price:"))
        self.checkout_button = page.get_by_role("button", name="Checkout")

    def item_row(self, product_name: str) -> Locator:
        """The basket row of the product called exactly `product_name`."""
        return row_with_cell(self.page, product_name)

    def checkout(self) -> None:
        """Start checkout. A guest is sent to the login page instead."""
        with allure.step("Check out"):
            self.checkout_button.click()
