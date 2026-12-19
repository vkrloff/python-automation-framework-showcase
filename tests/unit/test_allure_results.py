"""Finding one test's failure in raw Allure results, as the /file-jira-bug skill does (no SUT)."""

import json
from pathlib import Path

import pytest

from framework.reporting import Executor
from framework.reporting.allure_results import (
    AllureAttachment,
    AllureParameter,
    AllureResult,
    AllureStatusDetails,
    AllureStep,
    AmbiguousResultError,
    NoMatchingResultError,
    Status,
    TestDidNotFailError,
    build_report,
    clip,
    find_failed_result,
    matches,
)
from framework.reporting.find_failure import main

pytestmark = pytest.mark.unit

API_TITLE_PATH = ("tests", "api", "test_products.py")


def make_result(  # noqa: PLR0913 - one keyword per varied field keeps the tests readable
    *,
    name: str = "test_search[apple]",
    full_name: str = "tests.api.test_products#test_search",
    title_path: tuple[str, ...] = API_TITLE_PATH,
    status: Status = "failed",
    stop: int = 2000,
    steps: tuple[AllureStep, ...] = (),
    attachments: tuple[AllureAttachment, ...] = (),
) -> AllureResult:
    return AllureResult(
        uuid=f"{name}-{stop}",
        name=name,
        full_name=full_name,
        status=status,
        status_details=AllureStatusDetails(message="AssertionError: boom", trace="trace"),
        steps=steps,
        attachments=attachments,
        parameters=(AllureParameter(name="term", value="'apple'"),),
        title_path=title_path,
        test_case_id="0123456789abcdef0123456789abcdef",
        start=1_796_000_000_000,
        stop=stop,
    )


def write_results(folder: Path, *results: AllureResult) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for result in results:
        path = folder / f"{result.uuid}-result.json"
        path.write_text(result.model_dump_json(by_alias=True), encoding="utf-8")
    return folder


@pytest.mark.parametrize(
    ("result", "nodeid"),
    [
        (make_result(), "tests/api/test_products.py::test_search[apple]"),
        (
            make_result(
                name="test_ok",
                full_name="tests.api.test_auth.TestLogin#test_ok",
                title_path=("tests", "api", "test_auth.py", "TestLogin"),
            ),
            "tests/api/test_auth.py::TestLogin::test_ok",
        ),
        # @allure.title replaces the name: only the function name is known then.
        (make_result(name="Search finds apples"), "tests/api/test_products.py::test_search"),
    ],
    ids=["parametrized", "class", "allure-title"],
)
def test_nodeid_is_rebuilt_from_title_path(result: AllureResult, nodeid: str) -> None:
    assert result.nodeid == nodeid


@pytest.mark.parametrize(
    "query",
    [
        "test_search",
        "test_search[apple]",
        "tests.api.test_products#test_search",
        "tests/api/test_products.py::test_search[apple]",
        "tests/api/test_products.py::test_search",
        "  test_search  ",
    ],
)
def test_result_matches_every_way_of_naming_the_test(query: str) -> None:
    assert matches(make_result(), query)


@pytest.mark.parametrize(
    "query", ["test_sear", "tests/api/test_products.py::test_search[pear]", "test_products"]
)
def test_result_does_not_match_other_names(query: str) -> None:
    assert not matches(make_result(), query)


def test_fingerprint_label_is_shared_by_all_parameter_sets() -> None:
    apple, pear = make_result(), make_result(name="test_search[pear]")

    assert apple.fingerprint_label == pear.fingerprint_label == "ci-test-0123456789ab"


def test_latest_attempt_of_a_retried_test_is_returned(tmp_path: Path) -> None:
    write_results(tmp_path / "allure-results-api", make_result(stop=1000), make_result(stop=3000))

    _, result = find_failed_result(tmp_path, "test_search")

    assert result.stop == 3000


def test_failed_result_is_found_in_any_artifact_folder(tmp_path: Path) -> None:
    write_results(tmp_path / "allure-results-api", make_result(status="passed", name="other"))
    write_results(tmp_path / "allure-results-ui-2", make_result(status="broken"))

    path, result = find_failed_result(tmp_path, "test_search")

    assert path.parent.name == "allure-results-ui-2"
    assert result.status == "broken"


def test_several_failed_parameter_sets_are_ambiguous(tmp_path: Path) -> None:
    write_results(tmp_path, make_result(), make_result(name="test_search[pear]"))

    with pytest.raises(AmbiguousResultError) as error:
        find_failed_result(tmp_path, "test_search")

    assert error.value.candidates == [
        "tests/api/test_products.py::test_search[apple]",
        "tests/api/test_products.py::test_search[pear]",
    ]


def test_passed_test_is_reported_as_not_failed(tmp_path: Path) -> None:
    write_results(tmp_path, make_result(status="passed"))

    with pytest.raises(TestDidNotFailError, match="status: passed"):
        find_failed_result(tmp_path, "test_search")


def test_unknown_test_lists_the_tests_that_failed(tmp_path: Path) -> None:
    write_results(tmp_path, make_result(), make_result(name="other", status="passed"))

    with pytest.raises(NoMatchingResultError) as error:
        find_failed_result(tmp_path, "test_missing")

    assert error.value.failed_in_run == ["tests/api/test_products.py::test_search[apple]"]


def test_report_flattens_steps_and_reads_text_attachments(tmp_path: Path) -> None:
    folder = tmp_path / "allure-results-api"
    folder.mkdir()
    (folder / "curl-attachment.txt").write_text("curl -X GET http://sut/", encoding="utf-8")
    curl = AllureAttachment(name="curl", source="curl-attachment.txt", type="text/plain")
    screenshot = AllureAttachment(name="screenshot", source="shot.png", type="image/png")
    request_step = AllureStep(name="GET /rest/products", status="passed", attachments=(curl,))
    outer = AllureStep(name="Search", status="failed", steps=(request_step,))
    result = make_result(steps=(outer,), attachments=(screenshot,))

    report = build_report(write_results(folder, result) / "x", result, tmp_path)

    assert [(line.depth, line.name, line.status) for line in report.steps] == [
        (0, "Search", "failed"),
        (1, "GET /rest/products", "passed"),
    ]
    assert [(a.name, a.step, a.text) for a in report.attachments] == [
        ("screenshot", None, None),
        ("curl", "GET /rest/products", "curl -X GET http://sut/"),
    ]
    assert report.attachments[1].path == folder / "curl-attachment.txt"


def test_report_reads_launch_metadata_from_another_artifact(tmp_path: Path) -> None:
    api = tmp_path / "allure-results-api"
    api.mkdir()
    (api / "environment.properties").write_text(
        "JuiceShop.Image=bkimminich/juice-shop:v1.2.3\nGit.Commit=abc\n", encoding="utf-8"
    )
    executor = Executor(
        name="GitHub Actions",
        type="github",
        build_order=9,
        build_name="CI #9",
        build_url="https://github.example/run/1",
    )
    (api / "executor.json").write_text(executor.model_dump_json(by_alias=True), encoding="utf-8")
    result = make_result()
    ui = write_results(tmp_path / "allure-results-ui-1", result)

    report = build_report(ui / "x-result.json", result, tmp_path)

    assert report.environment == {
        "JuiceShop.Image": "bkimminich/juice-shop:v1.2.3",
        "Git.Commit": "abc",
    }
    assert report.executor == executor
    assert report.results_dir == ui


def test_clip_says_how_much_was_cut() -> None:
    assert clip("abcdef", 4) == "abcd\n... [2 more characters]"
    assert clip("abc", 4) == "abc"
    assert clip(None, 4) is None


def test_cli_prints_the_report_as_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_results(tmp_path, make_result())

    exit_code = main(["--results-dir", str(tmp_path), "--test", "test_search"])

    assert exit_code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["nodeid"] == "tests/api/test_products.py::test_search[apple]"
    assert report["message"] == "AssertionError: boom"


@pytest.mark.parametrize(
    ("results", "query", "exit_code"),
    [
        ((make_result(),), "test_missing", 2),
        ((make_result(), make_result(name="test_search[pear]")), "test_search", 3),
        ((make_result(status="passed"),), "test_search", 4),
    ],
    ids=["no-match", "ambiguous", "not-failed"],
)
def test_cli_exit_code_tells_why_no_report(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    results: tuple[AllureResult, ...],
    query: str,
    exit_code: int,
) -> None:
    write_results(tmp_path, *results)

    assert main(["--results-dir", str(tmp_path), "--test", query]) == exit_code
    captured = capsys.readouterr()
    assert captured.out == ""
    assert query in captured.err
