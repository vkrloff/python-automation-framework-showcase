"""Factory for product review texts."""

from typing import ClassVar
from uuid import uuid4


class ReviewFactory:
    MAX_LENGTH: ClassVar[int] = 160
    """The review field's `maxlength`."""

    @staticmethod
    def text() -> str:
        """A review text that is unique, so a test can find its own review among everyone's.

        Reviews are shared by all users and are never cleaned up, so a test cannot rely on how
        many there are. Plain words only: the review store is a deliberate NoSQL-injection target.
        """
        return f"QA review {uuid4().hex}: fresh and tasty."
