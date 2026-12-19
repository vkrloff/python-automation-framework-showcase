"""Rows of the SPA's tables (basket, addresses, delivery methods, cards, order summary)."""

from playwright.sync_api import Locator, Page


def row_with_cell(scope: Page | Locator, text: str) -> Locator:
    """The table row in `scope` that has a cell named exactly `text`.

    Also the way to reach the selection radios of the checkout tables: they have no accessible
    name, so they are found through the row they sit in.
    """
    page = scope if isinstance(scope, Page) else scope.page
    # Built from the page: a `has` locator is matched relative to each row, not to `scope`.
    cell = page.get_by_role("cell", name=text, exact=True)
    return scope.get_by_role("row").filter(has=cell)
