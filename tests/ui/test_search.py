"""Searching from the navbar."""

import re
from urllib.parse import quote

import pytest
from playwright.sync_api import Page, expect

from framework.api import ProductsClient
from framework.errors import PreconditionError
from framework.ui import SearchPage

pytestmark = pytest.mark.ui


@pytest.mark.parametrize("term", ["apple"])
def test_search_shows_matching_products(
    page: Page, products_client: ProductsClient, term: str
) -> None:
    expected_names = sorted(product.name for product in products_client.search(term))
    search_page = SearchPage(page).open()

    search_page.navbar.search(term)

    expect(page).to_have_url(re.compile(rf"/#/search\?q={re.escape(quote(term))}$"))
    page_size = search_page.page_size()
    if not 0 < len(expected_names) <= page_size:
        msg = (
            f"term {term!r} must match 1 to {page_size} products to fit on the first page, "
            f"the API returns {len(expected_names)}; choose another term"
        )
        raise PreconditionError(msg)
    expect(search_page.product_cards).to_have_count(len(expected_names))
    shown_names = sorted(name.strip() for name in search_page.product_names.all_inner_texts())
    assert shown_names == expected_names
