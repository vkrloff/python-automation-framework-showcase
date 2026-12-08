"""The signed-in user's basket."""

import re

from playwright.sync_api import Locator, Page

from framework.ui.pages.base_page import BasePage


class BasketPage(BasePage):
    PATH = "/#/basket"

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.heading = page.get_by_role("heading", level=1)
        """Reads "Your Basket (<email>)"."""
        self.total_price = page.get_by_text(re.compile(r"^Total Price:"))

    def item_row(self, product_name: str) -> Locator:
        """The basket row of the product called exactly `product_name`."""
        product_cell = self.page.get_by_role("cell", name=product_name, exact=True)
        return self.page.get_by_role("row").filter(has=product_cell)
