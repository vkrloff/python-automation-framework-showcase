"""Playwright page objects, components and browser state for the Juice Shop SPA.

Page objects express user actions and expose locators; tests make the assertions.
"""

from framework.ui.browser_state import sign_in, skip_onboarding
from framework.ui.components import Navbar, ProductCard, ProductDetailsDialog
from framework.ui.formatting import format_price
from framework.ui.pages import BasePage, BasketPage, LoginPage, SearchPage

__all__ = [
    "BasePage",
    "BasketPage",
    "LoginPage",
    "Navbar",
    "ProductCard",
    "ProductDetailsDialog",
    "SearchPage",
    "format_price",
    "sign_in",
    "skip_onboarding",
]
