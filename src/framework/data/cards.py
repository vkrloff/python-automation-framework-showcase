"""Factory for unique, randomised payment cards."""

import secrets
from typing import ClassVar
from uuid import uuid4

from framework.models import CardRequest


class CardFactory:
    EXPIRY_YEARS: ClassVar[range] = range(2080, 2100)
    """The only expiry years the SPA's payment form offers, so a card outside them could not be
    shown or chosen the way a user would."""
    CARD_NUMBER_DIGITS: ClassVar[int] = 16

    @classmethod
    def build(cls) -> CardRequest:
        return CardRequest(
            full_name=f"QA {uuid4().hex[:12]}",
            card_num=cls._random_card_number(),
            exp_month=1 + secrets.randbelow(12),
            exp_year=secrets.choice(cls.EXPIRY_YEARS),
        )

    @classmethod
    def _random_card_number(cls) -> int:
        # A leading non-zero digit keeps the number at exactly 16 digits.
        rest = cls.CARD_NUMBER_DIGITS - 1
        return int(f"4{secrets.randbelow(10**rest):0{rest}d}")
