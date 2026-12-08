"""Allure metadata files: contents on CI and locally, and defect category rules (no SUT needed)."""

import platform
import re
from pathlib import Path

import pytest

from framework.reporting import (
    Category,
    Executor,
    GitHubRun,
    LaunchSettings,
    load_categories,
    write_allure_metadata,
)

pytestmark = pytest.mark.unit

IMAGE = "bkimminich/juice-shop:v1.2.3"
MERGE_SHA = "a" * 40
HEAD_SHA = "b" * 40
UI_TIMEOUT = "UI expectation timeout (check locator or product)"

PUSH_ENV = {
    "GITHUB_ACTIONS": "true",
    "GITHUB_SERVER_URL": "https://github.example",
    "GITHUB_REPOSITORY": "owner/repo",
    "GITHUB_WORKFLOW": "CI",
    "GITHUB_RUN_ID": "987",
    "GITHUB_RUN_NUMBER": "42",
    "GITHUB_SHA": MERGE_SHA,
    "GITHUB_REF_NAME": "main",
    "GITHUB_HEAD_REF": "",  # set but empty on push
}
PULL_REQUEST_ENV = PUSH_ENV | {"GITHUB_REF_NAME": "7/merge", "GITHUB_HEAD_REF": "feature/x"}


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove CI variables so the tests behave the same locally and on GitHub Actions."""
    for name in (*PUSH_ENV, "JUICE_SHOP_IMAGE", "GIT_COMMIT"):
        monkeypatch.delenv(name, raising=False)


def set_env(monkeypatch: pytest.MonkeyPatch, variables: dict[str, str]) -> None:
    for name, value in variables.items():
        monkeypatch.setenv(name, value)


def write_and_read_environment(results_dir: Path) -> dict[str, str]:
    write_allure_metadata(results_dir, LaunchSettings(), GitHubRun.from_environment())
    lines = (results_dir / "environment.properties").read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", maxsplit=1) for line in lines)


def first_matching_category(status: str, message: str) -> str:
    """Pick a category like Allure 2: first match wins, regex is a full match with DOTALL."""

    def matches(category: Category) -> bool:
        return status in category.matched_statuses and (
            category.message_regex is None
            or re.fullmatch(category.message_regex, message, re.DOTALL) is not None
        )

    return next(category.name for category in load_categories() if matches(category))


def test_environment_on_push(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    set_env(monkeypatch, PUSH_ENV | {"JUICE_SHOP_IMAGE": IMAGE})

    assert write_and_read_environment(tmp_path) == {
        "JuiceShop.Image": IMAGE,
        "Python.Version": platform.python_version(),
        "Git.Branch": "main",
        "Git.Commit": MERGE_SHA,
    }


def test_environment_on_pull_request_uses_source_branch_and_commit(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    set_env(monkeypatch, PULL_REQUEST_ENV | {"GIT_COMMIT": HEAD_SHA})

    environment = write_and_read_environment(tmp_path)

    assert environment["Git.Branch"] == "feature/x"
    assert environment["Git.Commit"] == HEAD_SHA


def test_executor_links_to_ci_run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    set_env(monkeypatch, PUSH_ENV)

    write_allure_metadata(tmp_path, LaunchSettings(), GitHubRun.from_environment())

    content = (tmp_path / "executor.json").read_text(encoding="utf-8")
    assert '"buildUrl"' in content, "Allure expects camelCase keys"
    assert Executor.model_validate_json(content) == Executor(
        name="GitHub Actions",
        type="github",
        build_order=42,
        build_name="CI #42",
        build_url="https://github.example/owner/repo/actions/runs/987",
    )


def test_local_run_omits_unknown_values(tmp_path: Path) -> None:
    results_dir = tmp_path / "missing" / "allure-results"

    environment = write_and_read_environment(results_dir)

    assert environment == {"Python.Version": platform.python_version()}
    assert not (results_dir / "executor.json").exists()
    assert (results_dir / "categories.json").exists()


@pytest.mark.parametrize(
    ("status", "message", "expected"),
    [
        pytest.param(
            "broken",
            "requests.exceptions.ConnectionError: HTTPConnectionPool(host='localhost'):\nrefused",
            "Infrastructure problems",
            id="connection-error",
        ),
        pytest.param(
            "broken",
            "requests.exceptions.ReadTimeout: Read timed out. (read timeout=15.0)",
            "Infrastructure problems",
            id="read-timeout",
        ),
        pytest.param(
            "broken",
            "pydantic_core._pydantic_core.ValidationError: "
            "2 validation errors for ProductListResponse\ndata.0.price\n  Field required",
            "Product defects: API contract",
            id="response-contract",
        ),
        pytest.param(
            "broken",
            "pydantic_core._pydantic_core.ValidationError: "
            "1 validation error for RegisterRequest\nemail\n  Field required",
            "Test defects",
            id="request-built-wrong",
        ),
        pytest.param(
            "broken",
            "requests.exceptions.HTTPError: 500 Server Error: Internal Server Error for url: x",
            "Product defects",
            id="server-error",
        ),
        pytest.param(
            "broken",
            "requests.exceptions.HTTPError: 400 Client Error: Bad Request for url: x",
            "Test defects",
            id="client-error",
        ),
        pytest.param(
            "failed", "AssertionError: assert 200 == 201", "Product defects", id="assertion"
        ),
        pytest.param("broken", "KeyError: 'missing'", "Test defects", id="test-code-error"),
        # Messages below are copied from real Playwright 1.65 failures.
        pytest.param(
            "failed",
            "AssertionError: Locator expected to be visible\nActual value: None\n"
            "Error: element(s) not found \nCall log:\n"
            '  - Expect "to_be_visible" with timeout 5000ms',
            UI_TIMEOUT,
            id="ui-element-not-found",
        ),
        pytest.param(
            "failed",
            "AssertionError: Locator expected to have count '3'\nActual value: 0 \nCall log:",
            UI_TIMEOUT,
            id="ui-wrong-count",
        ),
        pytest.param(
            "broken",
            "playwright._impl._errors.TimeoutError: Locator.click: Timeout 1000ms exceeded.\n"
            'Call log:\n  - waiting for get_by_role("button", name="Nope")',
            UI_TIMEOUT,
            id="ui-action-timeout",
        ),
        pytest.param(
            "failed",
            "AssertionError: Page URL expected to be 're.compile('#/basket$')'\n"
            "Actual value: http://localhost:3000/#/login",
            "Product defects",
            id="ui-wrong-url",
        ),
        pytest.param(
            "broken",
            "playwright._impl._errors.Error: Page.goto: net::ERR_CONNECTION_REFUSED at "
            "http://localhost:3000/\nCall log:",
            "Infrastructure problems",
            id="ui-sut-down",
        ),
        pytest.param(
            "broken",
            "playwright._impl._errors.Error: BrowserType.launch: Executable doesn't exist at /x",
            "Infrastructure problems",
            id="ui-browser-missing",
        ),
        pytest.param(
            "broken",
            "framework.errors.PreconditionError: term 'juice' must match 1 to 15 products",
            "Test defects",
            id="precondition",
        ),
    ],
)
def test_category_rules(status: str, message: str, expected: str) -> None:
    assert first_matching_category(status, message) == expected
