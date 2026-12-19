"""Parsing of API responses whose shape needs special handling (no SUT needed)."""

import pytest

from framework.models import ProductReview, SecurityQuestion, UserSecurityQuestionResponse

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
