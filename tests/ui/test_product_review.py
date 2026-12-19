"""Writing a product review in the product details dialog.

Reviews are shared by all users and pile up across runs and parallel workers, so a test finds its
own review by its unique text and never relies on how many reviews there are.
"""

import pytest
from playwright.sync_api import Page, expect

from framework.api import ProductsClient
from framework.data import RegisteredAccount, ReviewFactory
from framework.models import Product
from framework.ui import ProductDetailsDialog, SearchPage

pytestmark = pytest.mark.ui


@pytest.fixture
def product(products_client: ProductsClient) -> Product:
    """Any product works: the test only looks at its own review."""
    return products_client.list_products()[0]


def _open_details(page: Page, product: Product) -> ProductDetailsDialog:
    return SearchPage(page).open(query=product.name).product_card(product.name).open_details()


def test_signed_in_user_posts_review(
    authenticated_page: Page,
    registered_user: RegisteredAccount,
    product: Product,
    products_client: ProductsClient,
) -> None:
    text = ReviewFactory.text()
    author = registered_user.credentials.email
    dialog = _open_details(authenticated_page, product)

    dialog.post_review(text)
    dialog.show_reviews()

    review = dialog.review(text)
    expect(review.root).to_contain_text(author)
    expect(review.edit_button).to_be_visible()
    stored = [r.author for r in products_client.list_reviews(product.id) if r.message == text]
    assert stored == [author], f"the API must hold exactly one review {text!r} by {author}"


def test_empty_review_cannot_be_sent(authenticated_page: Page, product: Product) -> None:
    dialog = _open_details(authenticated_page, product)

    expect(dialog.send_review_button).to_be_disabled()
