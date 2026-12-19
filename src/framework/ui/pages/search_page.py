"""Product grid: the home page, and search results when a query is given."""

from typing import Self
from urllib.parse import quote

from playwright.sync_api import Page

from framework.ui.components.product_card import ProductCard
from framework.ui.pages.base_page import BasePage


class SearchPage(BasePage):
    PATH = "/#/search"

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.product_cards = page.get_by_role("main").get_by_role("article")
        self.product_names = self.product_cards.get_by_role(
            "button", name=ProductCard.DETAILS_BUTTON_NAME
        )
        self.no_results_image = page.get_by_role("main").get_by_role("img", name="No results found")
        """Shown instead of the grid once a search has matched nothing."""
        self.paginator_status = page.get_by_role("main").get_by_role("status")
        """Reads e.g. "1 - 12 of 35" (with an en dash), or "0 of 0" when nothing matched."""
        self._page_size_select = page.get_by_role("combobox", name="Items per page:")

    def open(self, query: str | None = None) -> Self:
        """Open all products, or the search results for `query`."""
        return self._open(self.PATH if query is None else f"{self.PATH}?q={quote(query)}")

    def product_card(self, name: str) -> ProductCard:
        """The card of the product called exactly `name`."""
        image = self.page.get_by_role("img", name=name, exact=True)
        return ProductCard(self.product_cards.filter(has=image))

    def page_size(self) -> int:
        """How many products one page of results shows ("Items per page")."""
        return int(self._page_size_select.inner_text())
