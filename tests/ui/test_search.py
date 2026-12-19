"""Searching from the navbar."""

import re
from urllib.parse import quote
from uuid import uuid4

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


def test_search_without_matches_shows_no_results(
    page: Page, products_client: ProductsClient
) -> None:
    # Letters and digits only: quotes or SQL characters would trigger the SQL-injection challenge.
    term = f"nomatch{uuid4().hex}"
    if products_client.search(term):
        msg = f"term {term!r} must match no product; choose another term"
        raise PreconditionError(msg)
    search_page = SearchPage(page).open()

    search_page.navbar.search(term)

    expect(page).to_have_url(re.compile(rf"/#/search\?q={re.escape(term)}$"))
    # The image first: the grid is also empty while products are still loading, so a count of
    # zero on its own could pass too early.
    expect(search_page.no_results_image).to_be_visible()
    expect(search_page.product_cards).to_have_count(0)
    expect(search_page.paginator_status).to_have_text("0 of 0")
