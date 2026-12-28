"""Base HTTP client: base URL, timeouts, path templates and model (de)serialisation."""

from collections.abc import Mapping
from types import TracebackType
from typing import Self
from urllib.parse import quote

import requests
from pydantic import BaseModel

from framework.api.transport import (
    JSON_CONTENT_TYPE,
    AllureTransport,
    HttpRequest,
    RequestsTransport,
)
from framework.config import Settings


def join_url(base: str, path: str) -> str:
    """Join base URL and path with exactly one slash between them."""
    return f"{base.rstrip('/')}/{path.lstrip('/')}"


def fill_path(template: str, path_params: Mapping[str, str | int]) -> str:
    """Fill the `{placeholders}` of a path template, percent-encoding every value."""
    return template.format_map({k: quote(str(v), safe="") for k, v in path_params.items()})


class BaseApiClient:
    """Builds typed requests and hands them to a transport.

    Returns data; never asserts expected results.
    """

    def __init__(self, settings: Settings, transport: RequestsTransport | None = None) -> None:
        """`transport` defaults to one with its own session that reports to Allure.

        Clients given the same transport share its session, and so its authentication. Closing any
        of them closes that session.
        """
        self._base_url = settings.api_base_url
        self._timeout = (settings.connect_timeout, settings.read_timeout)
        self._transport = AllureTransport() if transport is None else transport

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        self._transport.close()

    def set_auth_token(self, token: str) -> None:
        """Send all further requests of this client's transport as the owner of `token`."""
        self._transport.set_auth_token(token)

    def request(
        self,
        method: str,
        path: str,
        *,
        path_params: Mapping[str, str | int] | None = None,
        body: BaseModel | None = None,
        params: Mapping[str, str] | None = None,
    ) -> requests.Response:
        """Send a request whose body (if any) is a Pydantic model, serialised by alias.

        Pass ids through `path_params` (`/rest/basket/{basket_id}`), not inside `path`: the
        template is the request's name, and it must not change with the id.
        """
        content = None
        if body is not None:
            content = (body.model_dump_json(by_alias=True, exclude_none=True), JSON_CONTENT_TYPE)
        return self._send(method, path, path_params=path_params, content=content, params=params)

    def request_raw_body(
        self,
        method: str,
        path: str,
        *,
        raw_body: str | bytes,
        content_type: str = JSON_CONTENT_TYPE,
        params: Mapping[str, str] | None = None,
    ) -> requests.Response:
        """Send `raw_body` exactly as given, bypassing model validation on purpose.

        Intended for negative tests only: malformed JSON, wrong types, missing fields.
        """
        return self._send(
            method, path, path_params=None, content=(raw_body, content_type), params=params
        )

    @staticmethod
    def parse[M: BaseModel](response: requests.Response, model: type[M]) -> M:
        """Parse a successful response into `model`; raise `HTTPError` on a non-2xx status.

        This is a precondition for the typed happy-path methods, not a test assertion.
        """
        response.raise_for_status()
        return model.model_validate_json(response.content)

    def _send(
        self,
        method: str,
        path_template: str,
        *,
        path_params: Mapping[str, str | int] | None,
        content: tuple[str | bytes, str] | None,
        params: Mapping[str, str] | None,
    ) -> requests.Response:
        """Send a request; `content` is the body and its content type."""
        data, content_type = content or (None, None)
        path = fill_path(path_template, path_params or {})
        return self._transport.send(
            HttpRequest(
                method=method,
                name=path_template,
                path=path,
                url=join_url(self._base_url, path),
                timeout=self._timeout,
                headers={"Content-Type": content_type} if content_type else {},
                data=data,
                params=params,
            )
        )
