"""Checkout, from a filled basket to the order confirmation.

The basket item, address and card are prepared through the API; the UI drives only the checkout
steps a customer goes through.
"""

from decimal import Decimal

import pytest
from playwright.sync_api import Page, expect
from pydantic import BaseModel, ConfigDict

from framework.api import BasketClient, CheckoutClient, OrdersClient
from framework.data import AddressFactory, CardFactory
from framework.models import (
    Address,
    Authentication,
    BasketItemRequest,
    Card,
    DeliveryMethod,
    Product,
)
from framework.ui import (
    AddressSelectPage,
    BasketPage,
    DeliveryMethodPage,
    OrderCompletionPage,
    OrderSummaryPage,
    PaymentPage,
    format_amount,
    mask_card_number,
)

pytestmark = pytest.mark.ui

ORDER_QUANTITY = 1


class PreparedCheckout(BaseModel):
    """What the API set up for the order: the product in the basket and the checkout choices."""

    model_config = ConfigDict(frozen=True)

    product: Product
    address: Address
    card: Card
    masked_card_number: str
    delivery: DeliveryMethod


@pytest.fixture
def prepared_checkout(
    product_in_stock: Product,
    user_authentication: Authentication,
    basket_client: BasketClient,
    checkout_client: CheckoutClient,
) -> PreparedCheckout:
    basket_client.add_item(
        BasketItemRequest(
            product_id=product_in_stock.id,
            basket_id=user_authentication.bid,
            quantity=ORDER_QUANTITY,
        )
    )
    card = CardFactory.build()
    return PreparedCheckout(
        product=product_in_stock,
        address=checkout_client.add_address(AddressFactory.build()),
        card=checkout_client.add_card(card),
        masked_card_number=mask_card_number(card.card_num),
        # The most expensive method, so the delivery line of the summary is not zero.
        delivery=max(checkout_client.list_delivery_methods(), key=lambda method: method.price),
    )


@pytest.mark.smoke
def test_checkout_places_order(
    authenticated_page: Page,
    prepared_checkout: PreparedCheckout,
    user_authentication: Authentication,
    basket_client: BasketClient,
    orders_client: OrdersClient,
) -> None:
    order = prepared_checkout
    items_total = _money(order.product.price) * ORDER_QUANTITY
    delivery_price = _money(order.delivery.price)
    total = items_total + delivery_price

    BasketPage(authenticated_page).open().checkout()
    address_page = AddressSelectPage(authenticated_page)
    expect(address_page.heading).to_be_visible()
    address_page.select(order.address.full_name)
    address_page.proceed()

    delivery_page = DeliveryMethodPage(authenticated_page)
    expect(delivery_page.heading).to_be_visible()
    delivery_page.select(order.delivery.name)
    delivery_page.proceed()

    payment_page = PaymentPage(authenticated_page)
    expect(payment_page.heading).to_be_visible()
    payment_page.select_card(order.masked_card_number)
    payment_page.proceed()

    summary_page = OrderSummaryPage(authenticated_page)
    expect(summary_page.amount("Items")).to_have_text(format_amount(items_total))
    expect(summary_page.amount("Delivery")).to_have_text(format_amount(delivery_price))
    expect(summary_page.amount("Total Price")).to_have_text(format_amount(total))
    summary_page.place_order()

    completion_page = OrderCompletionPage(authenticated_page)
    expect(authenticated_page).to_have_url(OrderCompletionPage.URL_PATTERN)
    expect(completion_page.heading).to_be_visible()
    expect(completion_page.delivery_note).to_contain_text(f"{order.delivery.eta} days")

    basket = basket_client.get_basket(user_authentication.bid)
    assert basket.products == [], "the basket must be empty once the order is placed"
    placed_orders = orders_client.track(completion_page.order_id())
    assert len(placed_orders) == 1, f"order {completion_page.order_id()} cannot be tracked"
    placed = placed_orders[0]
    assert placed.total_price == pytest.approx(float(total))
    assert placed.delivery_price == pytest.approx(order.delivery.price)
    assert placed.address_id == str(order.address.id)
    assert placed.payment_id == str(order.card.id)
    ordered = [(line.name, line.quantity) for line in placed.products]
    assert ordered == [(order.product.name, ORDER_QUANTITY)]


def _money(value: float) -> Decimal:
    """An API amount as an exact decimal, so sums do not pick up binary float error."""
    return Decimal(repr(value))
