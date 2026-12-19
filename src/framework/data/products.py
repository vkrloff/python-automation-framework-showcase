"""Choosing catalogue products that a test can rely on."""

from collections.abc import Iterable

from framework.models import Product, StockLevel


def pick_product_in_stock(
    products: Iterable[Product], stock: Iterable[StockLevel], *, quantity: int
) -> Product | None:
    """The product with the most units left among those a user can order `quantity` of.

    A product qualifies when its stock is at least `quantity` and its per-user limit, if any, allows
    `quantity`. Picking the best-stocked one leaves the most room for repeated and parallel runs
    against a database that is not reset; ties go to the lowest id so the choice is deterministic.
    Returns `None` when no product qualifies.
    """
    orderable = {
        level.product_id: level.quantity
        for level in stock
        if level.quantity >= quantity
        and (level.limit_per_user is None or level.limit_per_user >= quantity)
    }
    candidates = [product for product in products if product.id in orderable]
    if not candidates:
        return None
    return min(candidates, key=lambda product: (-orderable[product.id], product.id))
