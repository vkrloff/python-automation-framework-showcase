"""Factory for unique, randomised delivery addresses."""

import secrets
from uuid import uuid4

from framework.models import AddressRequest


class AddressFactory:
    @classmethod
    def build(cls) -> AddressRequest:
        """An address whose `full_name` is unique, so a test can find its row in the address list.

        Values stay inside the SPA's own limits (ZIP code up to 8 characters, street up to 160).
        """
        return AddressRequest(
            full_name=f"QA {uuid4().hex[:12]}",
            mobile_num=1_000_000_000 + secrets.randbelow(9_000_000_000),  # 10 digits
            zip_code=f"{secrets.randbelow(100_000):05d}",
            street_address=f"{1 + secrets.randbelow(999)} Test Street",
            city="Testville",
            state="Teststate",
            country="Testland",
        )
