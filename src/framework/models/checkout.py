"""Checkout data of a user: addresses, payment cards and delivery methods.

`/api/Addresss`, `/api/Cards` and `/api/Deliverys` (the misspelt plurals are the real paths).
"""

from framework.models.base import ApiModel, ApiRequest


class AddressRequest(ApiRequest):
    full_name: str
    mobile_num: int
    zip_code: str
    street_address: str
    city: str
    state: str | None = None
    country: str


class Address(ApiModel):
    id: int
    full_name: str
    street_address: str
    city: str
    country: str


class CardRequest(ApiRequest):
    full_name: str
    card_num: int
    exp_month: int
    exp_year: int


class Card(ApiModel):
    id: int
    full_name: str
    exp_month: int
    exp_year: int


class DeliveryMethod(ApiModel):
    id: int
    name: str
    price: float
    eta: int
    """Expected delivery time in days."""
