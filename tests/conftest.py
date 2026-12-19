"""Shared pytest fixtures: settings, API clients and per-test users."""

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path

import pytest

from framework.api import (
    AuthClient,
    BaseApiClient,
    BasketClient,
    CheckoutClient,
    OrdersClient,
    ProductsClient,
)
from framework.config import Settings, get_settings
from framework.data import RegisteredAccount, UserFactory, pick_product_in_stock
from framework.errors import PreconditionError
from framework.models import Authentication, Product


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    """Keep per-run cleanups away from pytest-xdist workers.

    Each worker configures its own pytest session, and some plugins clean shared folders there:
    - allure-pytest removes `--alluredir` when `--clean-alluredir` is given. The controller has
      already done it before it started the workers; a worker doing it again (for example one
      restarted after a crash) would delete results that other workers have written.
    - pytest-playwright deletes `--output` before the worker's first test, so a worker that
      starts late would delete screenshots and traces that other workers kept. Giving every worker
      its own subfolder makes it delete only its own.

    Runs before the plugins' own `pytest_configure`, which read these options.
    """
    worker_id = _xdist_worker_id(config)
    if worker_id is None:
        return
    config.option.clean_alluredir = False
    config.option.output = str(Path(config.option.output) / worker_id)


def _xdist_worker_id(config: pytest.Config) -> str | None:
    """`gw0`, `gw1`, ... in a pytest-xdist worker; `None` in the controller or a serial run."""
    workerinput: Mapping[str, object] | None = getattr(config, "workerinput", None)
    return None if workerinput is None else str(workerinput["workerid"])


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Immutable settings, safe to share across the whole session."""
    return get_settings()


@pytest.fixture
def auth_client(settings: Settings) -> Iterator[AuthClient]:
    """Anonymous auth client with its own HTTP session."""
    with AuthClient(settings) as client:
        yield client


@pytest.fixture
def products_client(settings: Settings) -> Iterator[ProductsClient]:
    with ProductsClient(settings) as client:
        yield client


@pytest.fixture
def product_in_stock(products_client: ProductsClient) -> Product:
    """A product a user can order one unit of: the best-stocked one (see `pick_product_in_stock`).

    Stock is shared by all tests and runs against the same database, so it is checked, not assumed.
    """
    product = pick_product_in_stock(
        products_client.list_products(), products_client.list_stock(), quantity=1
    )
    if product is None:
        msg = "no product has 1 unit in stock and a per-user limit that allows ordering it"
        raise PreconditionError(msg)
    return product


@pytest.fixture
def registered_user(auth_client: AuthClient) -> RegisteredAccount:
    """A fresh user, registered through the API, for every test."""
    credentials = UserFactory.build()
    user = auth_client.register(credentials.to_register_request())
    return RegisteredAccount(id=user.id, credentials=credentials)


@pytest.fixture
def authenticated_client(
    settings: Settings, registered_user: RegisteredAccount
) -> Iterator[AuthClient]:
    """A separate client logged in as `registered_user` (token never leaks to `auth_client`)."""
    with AuthClient(settings) as client:
        authentication = client.login(registered_user.credentials.to_login_request())
        client.set_auth_token(authentication.token)
        yield client


@pytest.fixture
def user_authentication(
    auth_client: AuthClient, registered_user: RegisteredAccount
) -> Authentication:
    """`registered_user`'s session (token, basket id), shared by API clients and the browser."""
    return auth_client.login(registered_user.credentials.to_login_request())


@contextmanager
def _signed_in[C: BaseApiClient](
    client_type: type[C], settings: Settings, authentication: Authentication
) -> Iterator[C]:
    with client_type(settings) as client:
        client.set_auth_token(authentication.token)
        yield client


@pytest.fixture
def checkout_client(
    settings: Settings, user_authentication: Authentication
) -> Iterator[CheckoutClient]:
    """Addresses, cards and delivery methods of `registered_user`."""
    with _signed_in(CheckoutClient, settings, user_authentication) as client:
        yield client


@pytest.fixture
def basket_client(
    settings: Settings, user_authentication: Authentication
) -> Iterator[BasketClient]:
    """The basket of `registered_user` (its id is `user_authentication.bid`)."""
    with _signed_in(BasketClient, settings, user_authentication) as client:
        yield client


@pytest.fixture
def orders_client(
    settings: Settings, user_authentication: Authentication
) -> Iterator[OrdersClient]:
    """Order tracking, as `registered_user`."""
    with _signed_in(OrdersClient, settings, user_authentication) as client:
        yield client
