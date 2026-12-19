"""Test data factories and the in-stock product picker (no SUT needed)."""

import pytest

from framework.data import (
    AddressFactory,
    CardFactory,
    ReviewFactory,
    UserFactory,
    pick_product_in_stock,
)
from framework.models import Product, StockLevel

pytestmark = pytest.mark.unit

ZIP_CODE_MAX_LENGTH = 8  # the SPA's limit
STREET_MAX_LENGTH = 160  # the SPA's limit


def _product(product_id: int) -> Product:
    return Product(
        id=product_id,
        name=f"Product {product_id}",
        description="",
        price=1.0,
        deluxe_price=1.0,
        image="product.jpg",
    )


def _stock(product_id: int, quantity: int, limit_per_user: int | None = None) -> StockLevel:
    return StockLevel(product_id=product_id, quantity=quantity, limit_per_user=limit_per_user)


def test_picks_the_best_stocked_product() -> None:
    products = [_product(1), _product(2), _product(3)]
    stock = [_stock(1, 10), _stock(2, 50), _stock(3, 20)]

    assert pick_product_in_stock(products, stock, quantity=1) == products[1]


def test_breaks_stock_ties_by_lowest_id() -> None:
    products = [_product(7), _product(3)]
    stock = [_stock(7, 5), _stock(3, 5)]

    picked = pick_product_in_stock(products, stock, quantity=1)

    assert picked is not None
    assert picked.id == 3


@pytest.mark.parametrize(
    "stock",
    [
        pytest.param([_stock(1, 2)], id="not enough stock"),
        pytest.param([_stock(1, 99, limit_per_user=2)], id="per-user limit too low"),
        pytest.param([], id="no stock entry"),
    ],
)
def test_skips_products_that_cannot_be_ordered(stock: list[StockLevel]) -> None:
    assert pick_product_in_stock([_product(1)], stock, quantity=3) is None


def test_per_user_limit_equal_to_quantity_is_enough() -> None:
    product = _product(1)

    assert pick_product_in_stock([product], [_stock(1, 9, limit_per_user=3)], quantity=3) == product


def test_card_factory_builds_cards_the_spa_can_show() -> None:
    card = CardFactory.build()

    assert len(str(card.card_num)) == CardFactory.CARD_NUMBER_DIGITS
    assert 1 <= card.exp_month <= 12
    assert card.exp_year in CardFactory.EXPIRY_YEARS


def test_card_factory_numbers_are_unique() -> None:
    numbers = {CardFactory.build().card_num for _ in range(50)}

    assert len(numbers) == 50


def test_address_factory_stays_within_spa_limits() -> None:
    address = AddressFactory.build()

    assert 1 <= len(address.zip_code) <= ZIP_CODE_MAX_LENGTH
    assert 1 <= len(address.street_address) <= STREET_MAX_LENGTH
    assert len(str(address.mobile_num)) == 10


def test_address_factory_names_are_unique() -> None:
    names = {AddressFactory.build().full_name for _ in range(50)}

    assert len(names) == 50


def test_review_texts_are_unique_and_fit_the_field() -> None:
    texts = {ReviewFactory.text() for _ in range(50)}

    assert len(texts) == 50
    assert all(len(text) <= ReviewFactory.MAX_LENGTH for text in texts)


def test_security_answers_are_unique() -> None:
    answers = {UserFactory.security_answer() for _ in range(50)}

    assert len(answers) == 50
    assert all(answers)
