"""Basket models (`/api/BasketItems`, `/rest/basket/{id}`).

These endpoints name foreign keys in PascalCase (`ProductId`, `BasketId`), so those fields carry
explicit aliases instead of the camelCase ones the base model generates.
"""

from pydantic import Field

from framework.models.base import ApiModel, ApiRequest
from framework.models.product import Product


class BasketItemRequest(ApiRequest):
    product_id: int = Field(alias="ProductId")
    basket_id: int = Field(alias="BasketId")
    quantity: int


class BasketItem(ApiModel):
    id: int
    product_id: int = Field(alias="ProductId")
    basket_id: int = Field(alias="BasketId")
    quantity: int


class BasketProduct(Product):
    """A product in a basket, with the basket line that holds it."""

    basket_item: BasketItem = Field(alias="BasketItem")


class Basket(ApiModel):
    id: int
    products: list[BasketProduct] = Field(alias="Products")
