"""Pydantic v2 models for Juice Shop API payloads."""

from framework.models.auth import Authentication, LoginRequest, LoginResponse
from framework.models.base import DataResponse
from framework.models.basket import Basket, BasketItem, BasketItemRequest, BasketProduct
from framework.models.checkout import Address, AddressRequest, Card, CardRequest, DeliveryMethod
from framework.models.order import (
    CheckoutRequest,
    OrderConfirmation,
    OrderDetails,
    OrderLine,
    OrderReference,
    TrackedOrder,
    TrackingEntry,
)
from framework.models.product import Product, ProductListResponse, StockLevel
from framework.models.review import ProductReview
from framework.models.user import (
    RegisteredUser,
    RegisterRequest,
    RegisterResponse,
    SecurityQuestion,
    UserSecurityQuestionResponse,
    WhoAmIResponse,
    WhoAmIUser,
)

__all__ = [
    "Address",
    "AddressRequest",
    "Authentication",
    "Basket",
    "BasketItem",
    "BasketItemRequest",
    "BasketProduct",
    "Card",
    "CardRequest",
    "CheckoutRequest",
    "DataResponse",
    "DeliveryMethod",
    "LoginRequest",
    "LoginResponse",
    "OrderConfirmation",
    "OrderDetails",
    "OrderLine",
    "OrderReference",
    "Product",
    "ProductListResponse",
    "ProductReview",
    "RegisterRequest",
    "RegisterResponse",
    "RegisteredUser",
    "SecurityQuestion",
    "StockLevel",
    "TrackedOrder",
    "TrackingEntry",
    "UserSecurityQuestionResponse",
    "WhoAmIResponse",
    "WhoAmIUser",
]
