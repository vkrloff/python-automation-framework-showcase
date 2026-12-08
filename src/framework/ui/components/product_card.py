"""A product tile in the product grid."""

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
        """Click "Add to Basket" and wait until the server has answered.

        Without the wait, a navigation right after the click could overtake the request.
        """
        with (
            allure.step("Add the product to the basket"),
            self.root.page.expect_response(_is_basket_update),
        ):
            self._add_to_basket_button.click()


def _is_basket_update(response: Response) -> bool:
    return "/api/BasketItems" in response.url and response.request.method in {"POST", "PUT"}
