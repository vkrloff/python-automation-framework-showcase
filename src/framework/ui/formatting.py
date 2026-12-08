"""How the SPA renders values, so tests can compare API data with what the user sees."""

from decimal import Decimal

CURRENCY_SIGN = "¤"


def format_price(price: float) -> str:
    """Render `price` like the SPA: JavaScript number formatting plus the currency sign.

    JavaScript prints the shortest representation (`1.99`, `5000`), as Python's `repr` does for
    floats, but without a trailing `.0`.
    """
    return f"{Decimal(repr(price)).normalize():f}{CURRENCY_SIGN}"
