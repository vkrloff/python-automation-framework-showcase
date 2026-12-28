"""Products that load test users can browse and order without causing false failures."""

import re
import secrets
from collections.abc import Iterable
from typing import ClassVar

from framework.errors import PreconditionError
from framework.models import Product, StockLevel


class Catalogue:
    """Hands out products, and keeps count of the units that checkouts will take.

    Adding a product to a basket is rejected when stock is short, and every order takes stock, so
    a long run could fail through its own success. Only products without a per-user limit are used,
    and checkouts reserve their units here first.
    """

    SAFETY_STOCK: ClassVar[int] = 5
    """Units of every product that are never handed out, so adding it to a basket always works."""

    def __init__(self, products: Iterable[Product], stock: Iterable[StockLevel]) -> None:
        self._products = {product.id: product for product in products}
        self._units = {
            level.product_id: level.quantity - self.SAFETY_STOCK
            for level in stock
            if level.product_id in self._products
            and level.limit_per_user is None
            and level.quantity > self.SAFETY_STOCK
        }
        if not self._units:
            msg = "no product without a per-user limit has enough stock for a load test"
            raise PreconditionError(msg)
        self._browsable = [self._products[product_id] for product_id in self._units]
        # Whole words only: a search term must not contain SQL characters, because the search is a
        # deliberate injection target.
        names = " ".join(product.name.lower() for product in self._browsable)
        self._search_terms: list[str] = sorted(set(re.findall(r"\b[a-z]{4,}\b", names)))

    def random_product(self) -> Product:
        """A product to look at or put in a basket, but not to order."""
        return secrets.choice(self._browsable)

    def random_search_term(self) -> str:
        """A word from a product name, so the search has at least one result."""
        return secrets.choice(self._search_terms)

    def reserve_unit(self) -> Product:
        """Take a unit of the best-stocked product; raise `PreconditionError` if none is left."""
        product_id = max(self._units, key=self._units.__getitem__)
        if self._units[product_id] == 0:
            msg = "the load test ordered all available stock; restart Juice Shop before a run"
            raise PreconditionError(msg)
        self._units[product_id] -= 1
        return self._products[product_id]
