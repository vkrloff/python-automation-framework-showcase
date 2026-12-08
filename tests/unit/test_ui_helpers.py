"""UI helpers that need no browser: price rendering and the sign-in script."""

import json

import pytest

from framework.models import Authentication
from framework.ui import format_price
from framework.ui.browser_state import session_script

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("price", "shown"),
    [(1.99, "1.99¤"), (0.89, "0.89¤"), (5000.0, "5000¤"), (9999.99, "9999.99¤"), (12.5, "12.5¤")],
)
def test_format_price_matches_javascript(price: float, shown: str) -> None:
    assert format_price(price) == shown


def test_session_script_escapes_values() -> None:
    token = "a'b\"c</script>\u2028"  # noqa: S105 - fake token with characters to escape
    script = session_script(
        "http://shop.example:3000/", Authentication(token=token, bid=7, umail="u@example")
    )

    assert f"setItem('token', {json.dumps(token)})" in script
    assert "setItem('bid', \"7\")" in script
    assert "\u2028" not in script, "raw line separators would break the script"


@pytest.mark.parametrize(
    ("base_url", "origin"),
    [
        ("http://localhost:3000", "http://localhost:3000"),
        ("https://shop.example:443/app/", "https://shop.example"),
        ("http://shop.example:80", "http://shop.example"),
    ],
)
def test_session_script_is_limited_to_the_sut_origin(base_url: str, origin: str) -> None:
    script = session_script(base_url, Authentication(token="t", bid=1, umail="u@example"))  # noqa: S106 - fake

    assert script.startswith(f"if (window.location.origin === {json.dumps(origin)})")
