"""Product details dialog."""

import pytest
from playwright.sync_api import Page, expect

from framework.api import ProductsClient
from framework.ui import SearchPage, format_price

pytestmark = pytest.mark.ui


def test_dialog_shows_name_and_price(page: Page, products_client: ProductsClient) -> None:
    product = products_client.list_products()[0]
    card = SearchPage(page).open(query=product.name).product_card(product.name)

    dialog = card.open_details()

    expect(dialog.name).to_have_text(product.name)
    expect(dialog.price).to_have_text(format_price(product.price))
