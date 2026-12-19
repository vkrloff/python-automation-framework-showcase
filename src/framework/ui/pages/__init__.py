"""Page objects: one class per SPA route."""

from framework.ui.pages.address_select_page import AddressSelectPage
from framework.ui.pages.base_page import BasePage
from framework.ui.pages.basket_page import BasketPage
from framework.ui.pages.delivery_method_page import DeliveryMethodPage
from framework.ui.pages.login_page import LoginPage
from framework.ui.pages.order_completion_page import OrderCompletionPage
from framework.ui.pages.order_summary_page import OrderSummaryPage
from framework.ui.pages.payment_page import PaymentPage
from framework.ui.pages.register_page import RegisterField, RegisterPage
from framework.ui.pages.search_page import SearchPage

__all__ = [
    "AddressSelectPage",
    "BasePage",
    "BasketPage",
    "DeliveryMethodPage",
    "LoginPage",
    "OrderCompletionPage",
    "OrderSummaryPage",
    "PaymentPage",
    "RegisterField",
    "RegisterPage",
    "SearchPage",
]
