"""Product catalogue, stock and review endpoints."""

from framework.api.base_client import BaseApiClient
from framework.models import (
    DataResponse,
    Product,
    ProductListResponse,
    ProductReview,
    StockLevel,
)


class ProductsClient(BaseApiClient):
    PRODUCTS_PATH = "/api/Products"
    SEARCH_PATH = "/rest/products/search"
    STOCK_PATH = "/api/Quantitys"
    REVIEWS_PATH = "/rest/products/{product_id}/reviews"

    def list_products(self) -> list[Product]:
        return self.parse(self.request("GET", self.PRODUCTS_PATH), ProductListResponse).data

    def search(self, query: str) -> list[Product]:
        response = self.request("GET", self.SEARCH_PATH, params={"q": query})
        return self.parse(response, ProductListResponse).data

    def list_stock(self) -> list[StockLevel]:
        response = self.request("GET", self.STOCK_PATH)
        return self.parse(response, DataResponse[list[StockLevel]]).data

    def list_reviews(self, product_id: int) -> list[ProductReview]:
        response = self.request("GET", self.REVIEWS_PATH, path_params={"product_id": product_id})
        return self.parse(response, DataResponse[list[ProductReview]]).data
