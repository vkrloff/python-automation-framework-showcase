"""Page objects: one class per SPA route."""

from framework.ui.pages.base_page import BasePage
from framework.ui.pages.basket_page import BasketPage
from framework.ui.pages.login_page import LoginPage
from framework.ui.pages.search_page import SearchPage

__all__ = ["BasePage", "BasketPage", "LoginPage", "SearchPage"]
