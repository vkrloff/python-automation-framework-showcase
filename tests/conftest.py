"""Shared pytest fixtures: settings, API clients and per-test users."""

from collections.abc import Iterator, Mapping
from pathlib import Path

import pytest

from framework.api import AuthClient, ProductsClient
from framework.config import Settings, get_settings
from framework.data import RegisteredAccount, UserFactory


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
