"""Top navigation bar, present on every page."""

import allure
from playwright.sync_api import Page


class Navbar:
    def __init__(self, page: Page) -> None:
        self.account_menu_button = page.get_by_role("button", name="Show/hide account menu")
        self.profile_menu_item = page.get_by_role("menuitem", name="Go to user profile")
        """Shows the signed-in user's email once the account menu is open."""
        self.basket_button = page.get_by_role("button", name="Show the shopping cart")
        self._open_search_button = page.get_by_role("button", name="Open search")
        # The search input has no accessible name; `#searchQuery` is the id of its host component.
        self._search_box = page.locator("#searchQuery").get_by_role("textbox")

    def search(self, term: str) -> None:
        with allure.step(f"Search for {term!r}"):
            self._open_search_button.click()
            self._search_box.fill(term)
            self._search_box.press("Enter")

    def open_account_menu(self) -> None:
        with allure.step("Open the account menu"):
            self.account_menu_button.click()

    def open_basket(self) -> None:
        with allure.step("Open the basket"):
            self.basket_button.click()
