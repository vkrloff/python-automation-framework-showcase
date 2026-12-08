"""Dialogs opened on top of a page."""

import re

import allure
from playwright.sync_api import Page

from framework.ui.formatting import CURRENCY_SIGN


class ProductDetailsDialog:
    """Opened from a product card: image, name, description, price and reviews."""

    def __init__(self, page: Page) -> None:
        self.root = page.get_by_role("dialog")
        self.name = self.root.get_by_role("heading", level=1)
        self.price = self.root.get_by_role("paragraph").filter(
            has_text=re.compile(f"{re.escape(CURRENCY_SIGN)}$")
        )
        self._close_button = self.root.get_by_role("button", name="Close Dialog")

    def close(self) -> None:
        with allure.step("Close the product details"):
            self._close_button.click()
