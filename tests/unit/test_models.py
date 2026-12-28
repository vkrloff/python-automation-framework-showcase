"""Parsing of API responses whose shape needs special handling (no SUT needed)."""

import pytest

from framework.models import (
    CheckoutRequest,
    OrderConfirmation,
    OrderDetails,
    ProductReview,
    SecurityQuestion,
    UserSecurityQuestionResponse,
)

pytestmark = pytest.mark.unit


def test_security_question_of_unknown_email_is_none() -> None:
    assert UserSecurityQuestionResponse.model_validate_json("{}").question is None


def test_security_question_of_known_email_is_parsed() -> None:
    body = '{"question": {"id": 2, "question": "Mother\'s maiden name?", "createdAt": "x"}}'

    parsed = UserSecurityQuestionResponse.model_validate_json(body)

    assert parsed.question == SecurityQuestion(id=2, question="Mother's maiden name?")


def test_review_id_comes_from_underscore_id() -> None:
    body = (
        '{"_id": "mRZFpaBKGeekPuuwa", "product": 1, "author": "admin@juice-sh.op",'
        ' "message": "One of my favorites!", "likesCount": 0, "likedBy": []}'
    )

    review = ProductReview.model_validate_json(body)

    assert review.id == "mRZFpaBKGeekPuuwa"
    assert review.author == "admin@juice-sh.op"


def test_checkout_request_is_nested_camel_case() -> None:
    request = CheckoutRequest(
        order_details=OrderDetails(address_id="7", delivery_method_id="1", payment_id="8")
    )

    assert request.model_dump(mode="json") == {
        "orderDetails": {"addressId": "7", "deliveryMethodId": "1", "paymentId": "8"}
    }


def test_order_confirmation_is_parsed() -> None:
    body = '{"orderConfirmation": "4047-c1bb9dee323e871c"}'

    parsed = OrderConfirmation.model_validate_json(body)

    assert parsed.order_confirmation == "4047-c1bb9dee323e871c"
