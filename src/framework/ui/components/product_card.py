"""A product tile in the product grid."""

import re
from typing import ClassVar

import allure
from playwright.sync_api import Locator, Response

from framework.ui.components.dialogs import ProductDetailsDialog


class ProductCard:
    DETAILS_BUTTON_NAME: ClassVar[str] = "Click for more information about the product"

    def __init__(self, root: Locator) -> None:
        self.root = root
        self.name = root.get_by_role("button", name=self.DETAILS_BUTTON_NAME)
        """The product name; clicking it opens the details dialog."""
        self._add_to_basket_button = root.get_by_role("button", name="Add to Basket")

    def open_details(self) -> ProductDetailsDialog:
        with allure.step("Open the product details"):
            self.name.click()
        return ProductDetailsDialog(self.root.page)

    def add_to_basket(self) -> None:
        """Signed in: click "Add to Basket" and wait until the server has answered.

        Without the wait, a navigation right after the click could overtake the request.
        """
        with (
            allure.step("Add the product to the basket"),
            self.root.page.expect_response(_is_basket_update),
        ):
            self._add_to_basket_button.click()

    def add_to_guest_basket(self) -> None:
        """As a guest: click "Add to Basket" and wait for the confirmation message.

        A guest's basket lives in the browser's sessionStorage and the click sends no request, so
        the message is the signal that the item has been stored.
        """
        with allure.step("Add the product to the guest basket"):
            self._add_to_basket_button.click()
            self.root.page.get_by_text(_GUEST_BASKET_CONFIRMATION).wait_for()


# Not anchored: a regex is matched against the raw text, which is padded with whitespace here.
_GUEST_BASKET_CONFIRMATION = re.compile(r"Placed .+ into basket\.")


def _is_basket_update(response: Response) -> bool:
    return "/api/BasketItems" in response.url and response.request.method in {"POST", "PUT"}
