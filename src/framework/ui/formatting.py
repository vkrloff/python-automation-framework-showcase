"""How the SPA renders values, so tests can compare API data with what the user sees."""

from decimal import Decimal

CURRENCY_SIGN = "¤"
CARD_MASK = "*" * 12


def format_price(price: float | Decimal) -> str:
    """Render `price` like the product grid and basket: JavaScript number formatting plus the sign.

    JavaScript prints the shortest representation (`1.99`, `5000`), as Python's `repr` does for
    floats, but without a trailing `.0`.
    """
    return f"{_to_decimal(price).normalize():f}{CURRENCY_SIGN}"


def format_amount(amount: float | Decimal) -> str:
    """Render `amount` like the checkout pages, which use JavaScript's `toFixed(2)` (`0.50¤`)."""
    return f"{_to_decimal(amount):.2f}{CURRENCY_SIGN}"


def mask_card_number(card_number: int) -> str:
    """Render a card number like the payment page: twelve asterisks and the last four digits."""
    return f"{CARD_MASK}{str(card_number)[-4:]}"


def _to_decimal(value: float | Decimal) -> Decimal:
    # `repr` gives the shortest decimal that round-trips, so 1.99 becomes Decimal("1.99") exactly.
    return value if isinstance(value, Decimal) else Decimal(repr(value))
