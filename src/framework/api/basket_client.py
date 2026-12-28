"""Basket contents and checkout of the authenticated user."""

from framework.api.base_client import BaseApiClient
from framework.models import (
    Basket,
    BasketItem,
    BasketItemRequest,
    CheckoutRequest,
    DataResponse,
    OrderConfirmation,
)


class BasketClient(BaseApiClient):
    BASKET_ITEMS_PATH = "/api/BasketItems"
    BASKET_ITEM_PATH = "/api/BasketItems/{item_id}"
    BASKET_PATH = "/rest/basket/{basket_id}"
    CHECKOUT_PATH = "/rest/basket/{basket_id}/checkout"

    def add_item(self, payload: BasketItemRequest) -> BasketItem:
        """Add a product that is not in the basket yet.

        A basket holds one line per product: adding the same product again answers 500.
        """
        response = self.request("POST", self.BASKET_ITEMS_PATH, body=payload)
        return self.parse(response, DataResponse[BasketItem]).data

    def remove_item(self, item_id: int) -> None:
        """Remove a basket line; `item_id` is `BasketItem.id`, not the product id."""
        path_params = {"item_id": item_id}
        self.request("DELETE", self.BASKET_ITEM_PATH, path_params=path_params).raise_for_status()

    def get_basket(self, basket_id: int) -> Basket:
        response = self.request("GET", self.BASKET_PATH, path_params={"basket_id": basket_id})
        return self.parse(response, DataResponse[Basket]).data

    def checkout(self, basket_id: int, payload: CheckoutRequest) -> OrderConfirmation:
        """Order the whole basket. This empties it and takes the units from stock."""
        path_params = {"basket_id": basket_id}
        response = self.request("POST", self.CHECKOUT_PATH, path_params=path_params, body=payload)
        return self.parse(response, OrderConfirmation)
