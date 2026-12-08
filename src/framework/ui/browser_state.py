"""Browser state that replaces UI clicks: dismissed onboarding popups and an API-based sign-in.

Juice Shop remembers dismissed popups in cookies. A signed-in session lives in three places: the
`token` cookie, `localStorage.token` (sent as a Bearer token) and `sessionStorage.bid` (the basket
id). Playwright's storage state does not cover sessionStorage, so an init script sets both storages.
"""

import json
from collections.abc import Mapping
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from playwright.sync_api import BrowserContext

from framework.models import Authentication

if TYPE_CHECKING:
    from playwright._impl._api_structures import SetCookieParam

ONBOARDING_COOKIES: Mapping[str, str] = {
    "welcomebanner_status": "dismiss",  # welcome banner
    "cookieconsent_status": "dismiss",  # cookie consent popup
    "language": "en",  # without it, a "language has been changed" snackbar appears
}
_DEFAULT_PORTS: Mapping[str, int] = {"http": 80, "https": 443}


def skip_onboarding(context: BrowserContext, base_url: str) -> None:
    """Mark the welcome banner and cookie consent as dismissed for every page of `context`."""
    context.add_cookies(
        [_cookie(name, value, base_url) for name, value in ONBOARDING_COOKIES.items()]
    )


def sign_in(context: BrowserContext, base_url: str, authentication: Authentication) -> None:
    """Give `context` the session the SPA creates after a login, without using the login page.

    The init script runs on every navigation, so the session is restored even after a logout.
    """
    context.add_cookies([_cookie("token", authentication.token, base_url)])
    context.add_init_script(session_script(base_url, authentication))


def session_script(base_url: str, authentication: Authentication) -> str:
    """JavaScript that stores the session in the SUT origin's storages and nowhere else."""
    origin = json.dumps(_origin(base_url))
    token = json.dumps(authentication.token)
    basket_id = json.dumps(str(authentication.bid))
    return (
        f"if (window.location.origin === {origin}) {{\n"
        f"  window.localStorage.setItem('token', {token});\n"
        f"  window.sessionStorage.setItem('bid', {basket_id});\n"
        "}"
    )


def _cookie(name: str, value: str, base_url: str) -> "SetCookieParam":
    return {"name": name, "value": value, "url": base_url}


def _origin(base_url: str) -> str:
    """The origin as `window.location.origin` reports it: default ports are left out."""
    url = urlsplit(base_url)
    if url.hostname is None:
        msg = f"base URL has no host: {base_url!r}"
        raise ValueError(msg)
    port = "" if url.port in {None, _DEFAULT_PORTS.get(url.scheme)} else f":{url.port}"
    return f"{url.scheme}://{url.hostname}{port}"
