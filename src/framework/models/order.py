"""Placing an order (`/rest/basket/{id}/checkout`) and tracking it (`/rest/track-order/{orderId}`).

The tracking endpoint stores ids as strings and masks the customer's email.
"""

from typing import Annotated

from pydantic import Field

from framework.models.base import ApiModel, ApiRequest


class OrderDetails(ApiRequest):
    """The customer's checkout choices.

    The ids are strings, as the frontend sends them: the order store keeps them unchanged, and
    `TrackedOrder` reads them back as strings.
    """

    address_id: str
    delivery_method_id: str
    payment_id: str
    """Id of a payment card."""


class CheckoutRequest(ApiRequest):
    order_details: OrderDetails


class OrderConfirmation(ApiModel):
    order_confirmation: str
    """Id of the placed order."""


class OrderLine(ApiModel):
    name: str
    quantity: int
    price: float
    total: float


class TrackedOrder(ApiModel):
    order_id: str
    total_price: float
    delivery_price: float
    address_id: str
    payment_id: str
    products: list[OrderLine]


class OrderReference(ApiModel):
    """What the endpoint returns for an id that matches no order: the id, echoed back."""

    order_id: str


type TrackingEntry = Annotated[TrackedOrder | OrderReference, Field(union_mode="left_to_right")]
"""One entry of a tracking response: a full order if the id matched, otherwise only the echo."""
