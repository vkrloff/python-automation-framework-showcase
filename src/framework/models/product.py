"""Product models (`/api/Products`, `/rest/products/search`) and stock levels (`/api/Quantitys`).

Timestamps are deliberately not modelled: the two endpoints return them in different formats.
"""

from typing import Literal

from pydantic import Field

from framework.models.base import ApiModel


class Product(ApiModel):
    id: int
    name: str
    description: str
    price: float
    deluxe_price: float
    image: str


class ProductListResponse(ApiModel):
    status: Literal["success"]
    data: list[Product]


class StockLevel(ApiModel):
    """How many units of a product are left (`/api/Quantitys`)."""

    product_id: int = Field(alias="ProductId")
    quantity: int
    limit_per_user: int | None
    """Most units one user may order; `None` means no limit."""
