"""Shown after an order has been placed: confirmation, delivery estimate and order id."""

import re
from typing import ClassVar

from playwright.sync_api import Page

from framework.ui.pages.base_page import BasePage


class OrderCompletionPage(BasePage):
    URL_PATTERN: ClassVar[re.Pattern[str]] = re.compile(r"/#/order-completion/([\w-]+)$")
    """The page has no fixed path: the order id is part of it. No named group, because Playwright
    also evaluates this pattern as a JavaScript regex (`to_have_url`)."""

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.heading = page.get_by_role("heading", name="Thank you for your purchase!")
        self.delivery_note = page.get_by_text(re.compile(r"^Your order will be delivered in"))

    def order_id(self) -> str:
        """The id of the order just placed, read from the current URL."""
        match = self.URL_PATTERN.search(self.page.url)
        if match is None:
            msg = f"not on the order completion page: {self.page.url}"
            raise ValueError(msg)
        return match[1]
