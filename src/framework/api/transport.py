"""How API clients send requests: a session plus what happens around each call.

Clients describe a request; a transport sends it. That keeps reporting out of the clients, so the
same clients can be used where Allure steps make no sense, such as load tests.
"""

from collections.abc import Mapping
from dataclasses import dataclass

import allure
import requests

from framework.api.allure_attach import attach_request, attach_response

JSON_CONTENT_TYPE = "application/json"


@dataclass(frozen=True, slots=True, kw_only=True)
class HttpRequest:
    """One HTTP request, ready to send."""

    method: str
    name: str
    """The path template (`/rest/basket/{basket_id}`): the same for every id, so requests to one
    endpoint can be grouped."""
    path: str
    """The real path, with parameters filled in and without the query string."""
    url: str
    timeout: tuple[float, float]
    """Connect and read timeouts in seconds."""
    headers: Mapping[str, str]
    data: str | bytes | None = None
    params: Mapping[str, str] | None = None


class RequestsTransport:
    """Sends requests through a `requests.Session` and reports nothing."""

    def __init__(self, session: requests.Session | None = None) -> None:
        self._session = requests.Session() if session is None else session
        self._session.headers["Accept"] = JSON_CONTENT_TYPE

    def send(self, request: HttpRequest) -> requests.Response:
        return self._session.request(
            request.method,
            request.url,
            headers=request.headers,
            data=request.data,
            params=request.params,
            timeout=request.timeout,
        )

    def set_auth_token(self, token: str) -> None:
        """Authenticate the session the way the Juice Shop frontend does.

        Most endpoints read the `Authorization: Bearer` header; some (e.g. `/rest/user/whoami`)
        read the `token` cookie, so both are set.
        """
        self._session.headers["Authorization"] = f"Bearer {token}"
        self._session.cookies.set("token", token)

    def close(self) -> None:
        self._session.close()


class AllureTransport(RequestsTransport):
    """Adds an Allure step with the request, a curl command and the response to every call."""

    def send(self, request: HttpRequest) -> requests.Response:
        # Prepared by hand, so the request is attached even when sending it fails.
        prepared = self._session.prepare_request(
            requests.Request(
                request.method,
                request.url,
                headers=request.headers,
                data=request.data,
                params=request.params,
            )
        )
        env = self._session.merge_environment_settings(prepared.url, {}, None, None, None)
        with allure.step(f"{request.method} {request.path}"):
            attach_request(prepared)
            response = self._session.send(prepared, timeout=request.timeout, **env)
            attach_response(response)
        return response
