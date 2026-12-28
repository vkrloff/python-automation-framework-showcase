"""What API clients hand to their transport, and what the transports send (no SUT needed)."""

from collections.abc import Iterator

import allure_commons
import pytest
import requests
from requests.adapters import BaseAdapter

from framework.api import (
    AllureTransport,
    AuthClient,
    BasketClient,
    HttpRequest,
    OrdersClient,
    ProductsClient,
    RequestsTransport,
)
from framework.config import Settings

pytestmark = pytest.mark.unit

BASE_URL = "http://sut.example"
EMPTY_LIST_BODY = b'{"status": "success", "data": []}'
EMPTY_BASKET_BODY = b'{"status": "success", "data": {"id": 7, "Products": []}}'


class StubAdapter(BaseAdapter):
    """Answers every request of a session without a network, or fails with `error`."""

    def __init__(self, body: bytes, error: requests.RequestException | None = None) -> None:
        super().__init__()
        self.sent: list[requests.PreparedRequest] = []
        self.timeouts: list[object] = []
        self._body = body
        self._error = error

    def send(
        self, request: requests.PreparedRequest, *args: object, **kwargs: object
    ) -> requests.Response:
        self.sent.append(request)
        self.timeouts.append(kwargs["timeout"])
        if self._error is not None:
            raise self._error
        response = requests.Response()
        response.status_code = 200
        response.url = request.url or ""
        response.request = request
        response._content = self._body
        return response

    def close(self) -> None:
        """Nothing to release."""


class RecordingTransport(RequestsTransport):
    """Keeps the `HttpRequest`s it was given."""

    def __init__(self, session: requests.Session) -> None:
        super().__init__(session)
        self.requests: list[HttpRequest] = []

    def send(self, request: HttpRequest) -> requests.Response:
        self.requests.append(request)
        return super().send(request)


class AllureSpy:
    """An Allure listener that keeps step titles and attachment names."""

    def __init__(self) -> None:
        self.steps: list[str] = []
        self.attachments: list[str] = []

    @allure_commons.hookimpl
    def start_step(self, uuid: str, title: str, params: object) -> None:
        self.steps.append(title)

    @allure_commons.hookimpl
    def attach_data(
        self, body: object, name: str, attachment_type: object, extension: object
    ) -> None:
        self.attachments.append(name)


@pytest.fixture
def settings() -> Settings:
    return Settings.model_validate(
        {"base_url": BASE_URL, "connect_timeout": 1.5, "read_timeout": 2.5}
    )


@pytest.fixture
def allure_spy() -> Iterator[AllureSpy]:
    spy = AllureSpy()
    allure_commons.plugin_manager.register(spy)
    yield spy
    allure_commons.plugin_manager.unregister(spy)


def stub_session(adapter: StubAdapter) -> requests.Session:
    session = requests.Session()
    session.mount("http://", adapter)
    return session


# ------------------------------------------------------------------------ request names


def test_request_name_is_the_path_template(settings: Settings) -> None:
    transport = RecordingTransport(stub_session(StubAdapter(EMPTY_BASKET_BODY)))

    BasketClient(settings, transport).get_basket(7)

    request = transport.requests[0]
    assert request.name == "/rest/basket/{basket_id}"
    assert request.path == "/rest/basket/7"
    assert request.url == f"{BASE_URL}/rest/basket/7"


def test_request_name_does_not_contain_the_query(settings: Settings) -> None:
    adapter = StubAdapter(EMPTY_LIST_BODY)
    transport = RecordingTransport(stub_session(adapter))

    ProductsClient(settings, transport).search("apple juice")

    assert transport.requests[0].name == "/rest/products/search"
    assert adapter.sent[0].url == f"{BASE_URL}/rest/products/search?q=apple+juice"


def test_path_parameters_are_percent_encoded(settings: Settings) -> None:
    adapter = StubAdapter(EMPTY_LIST_BODY)

    OrdersClient(settings, RequestsTransport(stub_session(adapter))).track("a/b?c")

    assert adapter.sent[0].url == f"{BASE_URL}/rest/track-order/a%2Fb%3Fc"


# ------------------------------------------------------------------------ sending


@pytest.mark.parametrize("transport_type", [RequestsTransport, AllureTransport])
def test_transports_send_the_same_request(
    settings: Settings, transport_type: type[RequestsTransport]
) -> None:
    adapter = StubAdapter(EMPTY_LIST_BODY)
    client = ProductsClient(settings, transport_type(stub_session(adapter)))
    client.set_auth_token("jwt")

    client.list_products()

    sent = adapter.sent[0]
    assert (sent.method, sent.url) == ("GET", f"{BASE_URL}/api/Products")
    assert sent.headers["Accept"] == "application/json"
    assert sent.headers["Authorization"] == "Bearer jwt"
    assert sent.headers["Cookie"] == "token=jwt"
    assert "Content-Type" not in sent.headers
    assert adapter.timeouts == [(1.5, 2.5)]


def test_clients_with_one_transport_share_authentication(settings: Settings) -> None:
    adapter = StubAdapter(EMPTY_LIST_BODY)
    transport = RequestsTransport(stub_session(adapter))

    AuthClient(settings, transport).set_auth_token("jwt")
    ProductsClient(settings, transport).list_products()

    assert adapter.sent[0].headers["Authorization"] == "Bearer jwt"


def test_clients_do_not_share_a_session_by_default(settings: Settings) -> None:
    with AuthClient(settings) as first, AuthClient(settings) as second:
        assert first._transport is not second._transport
        assert isinstance(first._transport, AllureTransport)


# ------------------------------------------------------------------------ Allure reporting


def test_allure_transport_reports_the_real_path(settings: Settings, allure_spy: AllureSpy) -> None:
    transport = AllureTransport(stub_session(StubAdapter(EMPTY_BASKET_BODY)))

    BasketClient(settings, transport).get_basket(7)

    assert allure_spy.steps == ["GET /rest/basket/7"]
    assert allure_spy.attachments == ["request", "curl", "response 200"]


def test_allure_transport_attaches_a_request_that_fails(
    settings: Settings, allure_spy: AllureSpy
) -> None:
    adapter = StubAdapter(b"", error=requests.ConnectionError("refused"))
    client = ProductsClient(settings, AllureTransport(stub_session(adapter)))

    with pytest.raises(requests.ConnectionError):
        client.list_products()

    assert allure_spy.attachments == ["request", "curl"]


def test_plain_transport_reports_nothing(settings: Settings, allure_spy: AllureSpy) -> None:
    transport = RequestsTransport(stub_session(StubAdapter(EMPTY_LIST_BODY)))

    ProductsClient(settings, transport).list_products()

    assert (allure_spy.steps, allure_spy.attachments) == ([], [])
