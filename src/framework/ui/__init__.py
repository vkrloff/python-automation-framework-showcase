"""Playwright page objects, components and browser state for the Juice Shop SPA.

Page objects express user actions and expose locators; tests make the assertions.
"""

from framework.ui.browser_state import sign_in, skip_onboarding
from framework.ui.components import (
    Navbar,
    ProductCard,
    ProductDetailsDialog,
    ReviewEntry,
    row_with_cell,
)
from framework.ui.formatting import format_amount, format_price, mask_card_number
from framework.ui.pages import (
    AddressSelectPage,
    BasePage,
    BasketPage,
    DeliveryMethodPage,
    LoginPage,
    OrderCompletionPage,
    OrderSummaryPage,
    PaymentPage,
    RegisterField,
    RegisterPage,
    SearchPage,
)

__all__ = [
    "AddressSelectPage",
    "BasePage",
    "BasketPage",
    "DeliveryMethodPage",
    "LoginPage",
    "Navbar",
    "OrderCompletionPage",
    "OrderSummaryPage",
    "PaymentPage",
    "ProductCard",
    "ProductDetailsDialog",
    "RegisterField",
    "RegisterPage",
    "ReviewEntry",
    "SearchPage",
    "format_amount",
    "format_price",
    "mask_card_number",
    "row_with_cell",
    "sign_in",
    "skip_onboarding",
]
