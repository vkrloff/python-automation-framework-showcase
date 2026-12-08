"""Common page object behaviour."""

from typing import ClassVar, Self

import allure
from playwright.sync_api import Page

from framework.ui.components.navbar import Navbar


class BasePage:
    """A route of the SPA. `PATH` is relative to the context's base URL."""

    PATH: ClassVar[str] = "/"

    def __init__(self, page: Page) -> None:
        self.page = page
        self.navbar = Navbar(page)

    def open(self) -> Self:
        return self._open(self.PATH)

    def _open(self, path: str) -> Self:
        with allure.step(f"Open {path}"):
            self.page.goto(path)
        return self
