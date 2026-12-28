"""Basket contents of the authenticated user."""

from framework.api.base_client import BaseApiClient
from framework.models import Basket, BasketItem, BasketItemRequest, DataResponse


class BasketClient(BaseApiClient):
    BASKET_ITEMS_PATH = "/api/BasketItems"
    BASKET_PATH = "/rest/basket/{basket_id}"

    def add_item(self, payload: BasketItemRequest) -> BasketItem:
        response = self.request("POST", self.BASKET_ITEMS_PATH, body=payload)
        return self.parse(response, DataResponse[BasketItem]).data

    def get_basket(self, basket_id: int) -> Basket:
        response = self.request("GET", self.BASKET_PATH, path_params={"basket_id": basket_id})
        return self.parse(response, DataResponse[Basket]).data
