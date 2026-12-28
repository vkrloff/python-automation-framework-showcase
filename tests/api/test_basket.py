"""Basket contents and checkout."""

import pytest

from framework.api import BasketClient, CheckoutClient, OrdersClient
from framework.data import AddressFactory, CardFactory
from framework.models import (
    Authentication,
    BasketItemRequest,
    CheckoutRequest,
    OrderDetails,
    Product,
)

pytestmark = pytest.mark.api

QUANTITY = 1


@pytest.fixture
def item_request(
    product_in_stock: Product, user_authentication: Authentication
) -> BasketItemRequest:
    return BasketItemRequest(
        product_id=product_in_stock.id, basket_id=user_authentication.bid, quantity=QUANTITY
    )


@pytest.fixture
def order_details(checkout_client: CheckoutClient) -> OrderDetails:
    """Checkout choices with a new address and card, and the most expensive delivery."""
    delivery = max(checkout_client.list_delivery_methods(), key=lambda method: method.price)
    return OrderDetails(
        address_id=str(checkout_client.add_address(AddressFactory.build()).id),
        delivery_method_id=str(delivery.id),
        payment_id=str(checkout_client.add_card(CardFactory.build()).id),
    )


def test_removed_item_leaves_the_basket(
    basket_client: BasketClient,
    user_authentication: Authentication,
    item_request: BasketItemRequest,
) -> None:
    item = basket_client.add_item(item_request)
    added = basket_client.get_basket(user_authentication.bid).products
    assert [product.basket_item.id for product in added] == [item.id]

    basket_client.remove_item(item.id)

    assert basket_client.get_basket(user_authentication.bid).products == []


def test_checkout_places_a_trackable_order(
    basket_client: BasketClient,
    orders_client: OrdersClient,
    product_in_stock: Product,
    item_request: BasketItemRequest,
    order_details: OrderDetails,
) -> None:
    basket_id = item_request.basket_id
    basket_client.add_item(item_request)

    confirmation = basket_client.checkout(basket_id, CheckoutRequest(order_details=order_details))

    assert basket_client.get_basket(basket_id).products == []
    orders = orders_client.track(confirmation.order_confirmation)
    assert len(orders) == 1, f"order {confirmation.order_confirmation} cannot be tracked"
    order = orders[0]
    assert order.address_id == order_details.address_id
    assert order.payment_id == order_details.payment_id
    assert [(line.name, line.quantity) for line in order.products] == [
        (product_in_stock.name, QUANTITY)
    ]
    items_total = product_in_stock.price * QUANTITY
    assert order.delivery_price > 0
    assert order.total_price == pytest.approx(items_total + order.delivery_price)
