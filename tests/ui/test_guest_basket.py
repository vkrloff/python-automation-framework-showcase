"""A guest's basket and the login that checkout asks for.

The login goes through the login form on purpose: the round trip from checkout to the login page
and back to the basket is what these tests are about.
"""

import re

import pytest
from playwright.sync_api import Page, expect

from framework.api import BasketClient
from framework.data import RegisteredAccount
from framework.models import Authentication, Product
from framework.ui import BasketPage, LoginPage, SearchPage

pytestmark = pytest.mark.ui


def test_guest_basket_is_kept_after_login(
    page: Page,
    product_in_stock: Product,
    registered_user: RegisteredAccount,
    user_authentication: Authentication,
    basket_client: BasketClient,
) -> None:
    product = product_in_stock
    search_page = SearchPage(page).open(query=product.name)
    search_page.product_card(product.name).add_to_guest_basket()
    search_page.navbar.open_basket()

    basket_page = BasketPage(page)
    expect(basket_page.heading).to_have_text("Your Basket (anonymous)")
    expect(basket_page.item_row(product.name)).to_be_visible()

    basket_page.checkout()

    expect(page).to_have_url(re.compile(r"/#/login\?redirectUrl=%2Fbasket$"))
    LoginPage(page).login(registered_user.credentials)

    expect(page).to_have_url(re.compile(r"/#/basket$"))
    expect(basket_page.heading).to_have_text(f"Your Basket ({registered_user.credentials.email})")
    expect(basket_page.item_row(product.name)).to_be_visible()
    basket = basket_client.get_basket(user_authentication.bid)
    in_basket = [(item.id, item.basket_item.quantity) for item in basket.products]
    assert in_basket == [(product.id, 1)], "the guest's item must be in the user's basket"
