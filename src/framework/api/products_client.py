"""Product catalogue and stock endpoints."""

from framework.api.base_client import BaseApiClient
from framework.models import DataResponse, Product, ProductListResponse, StockLevel


class ProductsClient(BaseApiClient):
    PRODUCTS_PATH = "/api/Products"
    SEARCH_PATH = "/rest/products/search"
    STOCK_PATH = "/api/Quantitys"

    def list_products(self) -> list[Product]:
        return self.parse(self.request("GET", self.PRODUCTS_PATH), ProductListResponse).data

    def search(self, query: str) -> list[Product]:
        response = self.request("GET", self.SEARCH_PATH, params={"q": query})
        return self.parse(response, ProductListResponse).data

    def list_stock(self) -> list[StockLevel]:
        response = self.request("GET", self.STOCK_PATH)
        return self.parse(response, DataResponse[list[StockLevel]]).data
