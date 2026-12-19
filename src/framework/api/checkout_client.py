"""A user's checkout data: delivery addresses, payment cards and delivery methods."""

from framework.api.base_client import BaseApiClient
from framework.models import (
    Address,
    AddressRequest,
    Card,
    CardRequest,
    DataResponse,
    DeliveryMethod,
)


class CheckoutClient(BaseApiClient):
    ADDRESSES_PATH = "/api/Addresss"
    CARDS_PATH = "/api/Cards"
    DELIVERY_METHODS_PATH = "/api/Deliverys"

    def add_address(self, payload: AddressRequest) -> Address:
        response = self.request("POST", self.ADDRESSES_PATH, body=payload)
        return self.parse(response, DataResponse[Address]).data

    def add_card(self, payload: CardRequest) -> Card:
        response = self.request("POST", self.CARDS_PATH, body=payload)
        return self.parse(response, DataResponse[Card]).data

    def list_delivery_methods(self) -> list[DeliveryMethod]:
        response = self.request("GET", self.DELIVERY_METHODS_PATH)
        return self.parse(response, DataResponse[list[DeliveryMethod]]).data
