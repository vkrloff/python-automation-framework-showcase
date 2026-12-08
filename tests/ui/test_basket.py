"""Basket of a signed-in user."""

import pytest
from playwright.sync_api import Page, expect

from framework.api import ProductsClient
from framework.ui import BasketPage, SearchPage, format_price

pytestmark = pytest.mark.ui


@pytest.mark.smoke
def test_added_product_is_in_basket(
    authenticated_page: Page, products_client: ProductsClient
) -> None:
    product = products_client.list_products()[0]
    search_page = SearchPage(authenticated_page).open(query=product.name)

    search_page.product_card(product.name).add_to_basket()
    search_page.navbar.open_basket()

    item = BasketPage(authenticated_page).item_row(product.name)
    expect(item).to_be_visible()
    expect(item).to_contain_text(format_price(product.price))
