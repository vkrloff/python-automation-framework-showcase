"""Slack notifications from CI: notify policy, previous-run lookup and message (no SUT needed)."""

import json
from pathlib import Path

import pytest

from framework.notifications import (
    CommitInfo,
    JobResult,
    NeededJob,
    Notification,
    ReportInfo,
    RunStatus,
    SlackMessage,
    WorkflowRun,
    build_message,
    choose_notification,
    escape_mrkdwn,
    overall_status,
    previous_conclusion,
)
from framework.notifications.cli import main
from framework.notifications.slack import ActionsBlock, HeaderBlock, SectionBlock
from framework.performance import (
    LoadProfile,
    LoadVerdict,
    StageResult,
    VerdictStatus,
)
from framework.reporting import AllureStatistic, GitHubRun, load_statistic

pytestmark = pytest.mark.unit

SHA = "0123456789abcdef0123456789abcdef01234567"
CURRENT_RUN_NUMBER = 42
REPORT_URL = "https://owner.github.io/repo"
STATISTIC = AllureStatistic(passed=40, failed=2, broken=1, skipped=3, unknown=0, total=46)
COMMIT = CommitInfo(sha=SHA, subject="feat(ui): add checkout test (#9)", author="Jane Doe")

GITHUB_ENV = {
    "GITHUB_SERVER_URL": "https://github.example",
    "GITHUB_REPOSITORY": "owner/repo",
    "GITHUB_WORKFLOW": "CI",
    "GITHUB_RUN_ID": "987",
    "GITHUB_RUN_NUMBER": str(CURRENT_RUN_NUMBER),
    "GITHUB_SHA": SHA,
    "GITHUB_REF_NAME": "main",
}
NOTIFY_ENV_NAMES = (
    "NEEDS",
    "PREVIOUS_ATTEMPT_CONCLUSION",
    "SLACK_TEST",
    "COMMIT_SUBJECT",
    "COMMIT_AUTHOR",
    "REPORT_URL",
    "GITHUB_OUTPUT",
    "GITHUB_HEAD_REF",
)


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove CI variables so the tests behave the same locally and on GitHub Actions."""
    for name in (*GITHUB_ENV, *NOTIFY_ENV_NAMES):
        monkeypatch.delenv(name, raising=False)


def github_run(branch: str = "main") -> GitHubRun:
    return GitHubRun(
        server_url="https://github.example",
        repository="owner/repo",
        workflow="CI",
        run_id=987,
        run_number=CURRENT_RUN_NUMBER,
        sha=SHA,
        ref_name=branch,
    )


def main_run(run_number: int, conclusion: str | None, **changes: str) -> WorkflowRun:
    """A completed push run on main, with optional field overrides."""
    fields: dict[str, str | int | None] = {
        "id": 1000 + run_number,
        "run_number": run_number,
        "status": "completed",
        "conclusion": conclusion,
        "event": "push",
        "head_branch": "main",
    }
    return WorkflowRun.model_validate(fields | changes)


def needs(*results: JobResult) -> dict[str, NeededJob]:
    return {f"job{index}": NeededJob(result=result) for index, result in enumerate(results)}


# ------------------------------------------------------------------------ overall status


@pytest.mark.parametrize(
    ("results", "expected"),
    [
        pytest.param((JobResult.SUCCESS, JobResult.SUCCESS), RunStatus.SUCCESS, id="all-green"),
        pytest.param((JobResult.SUCCESS, JobResult.SKIPPED), RunStatus.SUCCESS, id="skipped-ok"),
        pytest.param((JobResult.FAILURE, JobResult.SKIPPED), RunStatus.FAILURE, id="failure"),
        pytest.param(
            (JobResult.CANCELLED, JobResult.FAILURE), RunStatus.FAILURE, id="failure-wins"
        ),
        pytest.param((JobResult.SUCCESS, JobResult.CANCELLED), RunStatus.CANCELLED, id="cancel"),
    ],
)
def test_overall_status(results: tuple[JobResult, ...], expected: RunStatus) -> None:
    assert overall_status(needs(*results)) is expected


# ------------------------------------------------------------------------ previous main run


def test_previous_run_is_highest_lower_run_number_in_any_order() -> None:
    runs = [main_run(39, "success"), main_run(41, "failure"), main_run(40, "success")]

    assert previous_conclusion(runs, CURRENT_RUN_NUMBER) == "failure"


def test_newer_run_that_finished_first_is_ignored() -> None:
    runs = [main_run(43, "success"), main_run(41, "failure")]

    assert previous_conclusion(runs, CURRENT_RUN_NUMBER) == "failure"


def test_current_run_is_ignored() -> None:
    runs = [main_run(CURRENT_RUN_NUMBER, "success"), main_run(41, "failure")]

    assert previous_conclusion(runs, CURRENT_RUN_NUMBER) == "failure"


@pytest.mark.parametrize("conclusion", ["cancelled", "skipped", None])
def test_runs_without_a_verdict_are_passed_over(conclusion: str | None) -> None:
    runs = [main_run(41, conclusion), main_run(40, "failure")]

    assert previous_conclusion(runs, CURRENT_RUN_NUMBER) == "failure"


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"event": "pull_request"}, id="pull-request"),
        pytest.param({"event": "workflow_dispatch"}, id="manual-run"),
        pytest.param({"head_branch": "feature/x"}, id="other-branch"),
        pytest.param({"status": "in_progress"}, id="not-completed"),
    ],
)
def test_only_completed_push_runs_on_main_count(changes: dict[str, str]) -> None:
    runs = [main_run(41, "success", **changes), main_run(40, "failure")]

    assert previous_conclusion(runs, CURRENT_RUN_NUMBER) == "failure"


def test_rerun_compares_with_its_previous_attempt() -> None:
    runs = [main_run(41, "success")]

    assert previous_conclusion(runs, CURRENT_RUN_NUMBER, "failure") == "failure"


def test_no_previous_run_is_unknown() -> None:
    assert previous_conclusion([main_run(43, "failure")], CURRENT_RUN_NUMBER) is None


# ------------------------------------------------------------------------ notify policy


@pytest.mark.parametrize(
    ("status", "previous", "test_mode", "expected"),
    [
        pytest.param(RunStatus.FAILURE, "success", False, Notification.FAILED, id="failed"),
        pytest.param(RunStatus.FAILURE, "failure", False, Notification.FAILED, id="still-failing"),
        pytest.param(RunStatus.FAILURE, None, False, Notification.FAILED, id="failed-no-history"),
        pytest.param(RunStatus.SUCCESS, "failure", False, Notification.FIXED, id="fixed"),
        pytest.param(RunStatus.SUCCESS, "timed_out", False, Notification.FIXED, id="fixed-timeout"),
        pytest.param(RunStatus.SUCCESS, "success", False, None, id="still-green"),
        pytest.param(RunStatus.SUCCESS, None, False, None, id="green-no-history"),
        pytest.param(RunStatus.CANCELLED, "failure", False, None, id="cancelled"),
        pytest.param(RunStatus.SUCCESS, "success", True, Notification.PASSED, id="test-passed"),
        pytest.param(RunStatus.FAILURE, None, True, Notification.FAILED, id="test-failed"),
        pytest.param(RunStatus.CANCELLED, None, True, Notification.CANCELLED, id="test-cancel"),
    ],
)
def test_choose_notification(
    status: RunStatus, previous: str | None, test_mode: bool, expected: Notification | None
) -> None:
    assert choose_notification(status, previous, test_mode=test_mode) is expected


# ------------------------------------------------------------------------ Allure summary


def test_load_statistic_from_allure_summary(tmp_path: Path) -> None:
    summary = tmp_path / "summary.json"
    summary.write_text(
        json.dumps(
            {
                "reportName": "Allure Report",
                "testRuns": [],
                "statistic": STATISTIC.model_dump(),
                "time": {"start": 1, "stop": 2, "duration": 1},
            }
        ),
        encoding="utf-8",
    )

    assert load_statistic(summary) == STATISTIC


# ------------------------------------------------------------------------ message


def blocks_of[BlockT: (HeaderBlock, SectionBlock, ActionsBlock)](
    message: SlackMessage, block_type: type[BlockT]
) -> list[BlockT]:
    return [block for block in message.blocks if isinstance(block, block_type)]


def section_texts(message: SlackMessage) -> str:
    """All mrkdwn of the sections, joined, for content checks."""
    parts: list[str] = []
    for section in blocks_of(message, SectionBlock):
        parts.extend(field.text for field in section.fields or ())
        if section.text is not None:
            parts.append(section.text.text)
    return "\n".join(parts)


def button_urls(message: SlackMessage) -> dict[str, str]:
    actions = blocks_of(message, ActionsBlock)
    return {button.text.text: button.url for block in actions for button in block.elements}


def test_failure_message_has_run_facts_totals_and_links() -> None:
    report = ReportInfo(statistic=STATISTIC, url=REPORT_URL)

    message = build_message(Notification.FAILED, github_run(), COMMIT, report)

    assert blocks_of(message, HeaderBlock)[0].text.text == ":x: CI failed on main"
    assert message.text == "CI failed on main: 0123456 feat(ui): add checkout test (#9)"
    texts = section_texts(message)
    for expected in (
        "CI #42",
        "`main`",
        f"<https://github.example/owner/repo/commit/{SHA}|`0123456`>",
        "Jane Doe",
        "40 passed",
        "2 failed",
        "1 broken",
        "3 skipped",
        "(46 total)",
    ):
        assert expected in texts
    assert button_urls(message) == {
        "CI run": "https://github.example/owner/repo/actions/runs/987",
        "Allure report": REPORT_URL,
    }


def test_fixed_message_headline() -> None:
    message = build_message(Notification.FIXED, github_run(), COMMIT, ReportInfo())

    assert blocks_of(message, HeaderBlock)[0].text.text == ":white_check_mark: CI fixed on main"


def test_test_mode_prefixes_header_and_fallback_text() -> None:
    message = build_message(
        Notification.PASSED, github_run("feature/x"), COMMIT, ReportInfo(), test_mode=True
    )

    header = blocks_of(message, HeaderBlock)[0].text.text
    assert header == "[TEST] :white_check_mark: CI passed on feature/x"
    assert message.text.startswith("[TEST] CI passed on feature/x")


def test_without_report_there_is_no_report_button_and_no_totals() -> None:
    message = build_message(Notification.FAILED, github_run(), COMMIT, ReportInfo())

    assert "No test report" in section_texts(message)
    assert list(button_urls(message)) == ["CI run"]


def test_commit_subject_is_escaped_first_line_and_shortened() -> None:
    subject = "fix: handle <script> & friends " + "x" * 200 + "\n\nLong body"
    commit = CommitInfo(sha=SHA, subject=subject, author="A <a@example.com>")

    message = build_message(Notification.FAILED, github_run(), commit, ReportInfo())

    texts = section_texts(message)
    assert "fix: handle &lt;script&gt; &amp; friends" in texts
    assert "<script>" not in texts
    assert "Long body" not in texts
    assert "…" in texts
    assert "A &lt;a@example.com&gt;" in texts


def test_escape_mrkdwn() -> None:
    assert escape_mrkdwn("a < b && c > d") == "a &lt; b &amp;&amp; c &gt; d"


def test_payload_json_leaves_out_unset_fields() -> None:
    message = build_message(Notification.FIXED, github_run(), COMMIT, ReportInfo())

    payload = json.loads(message.to_json())

    assert [block["type"] for block in payload["blocks"]] == [
        "header",
        "section",
        "section",
        "actions",
    ]
    assert "text" not in payload["blocks"][1], "the fields section has no text"
    assert "style" not in payload["blocks"][3]["elements"][0], "only failures get a danger button"


# ------------------------------------------------------------------------ CLI


@pytest.fixture
def cli_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Environment of the notify job on main; returns the `$GITHUB_OUTPUT` file."""
    github_output = tmp_path / "github-output"
    variables = GITHUB_ENV | {
        "COMMIT_SUBJECT": COMMIT.subject,
        "COMMIT_AUTHOR": COMMIT.author,
        "GITHUB_OUTPUT": str(github_output),
    }
    for name, value in variables.items():
        monkeypatch.setenv(name, value)
    return github_output


def set_needs(monkeypatch: pytest.MonkeyPatch, *results: JobResult) -> None:
    jobs = {
        name: job.model_dump(mode="json") | {"outputs": {}} for name, job in needs(*results).items()
    }
    monkeypatch.setenv("NEEDS", json.dumps(jobs))


def write_runs(path: Path, *runs: WorkflowRun) -> Path:
    path.write_text(
        json.dumps({"total_count": len(runs), "workflow_runs": [run.model_dump() for run in runs]}),
        encoding="utf-8",
    )
    return path


def test_cli_writes_payload_on_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, cli_env: Path
) -> None:
    set_needs(monkeypatch, JobResult.SUCCESS, JobResult.FAILURE)
    monkeypatch.setenv("REPORT_URL", REPORT_URL)
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps({"statistic": STATISTIC.model_dump()}), encoding="utf-8")
    runs = write_runs(tmp_path / "runs.json", main_run(41, "success"))
    output = tmp_path / "slack-payload.json"

    notification = main(["--summary", str(summary), "--runs", str(runs), "--output", str(output)])

    assert notification is Notification.FAILED
    assert cli_env.read_text(encoding="utf-8") == "notify=true\n"
    message = SlackMessage.model_validate_json(output.read_text(encoding="utf-8"))
    assert "Allure report" in button_urls(message)


def test_cli_failure_needs_no_run_history(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    cli_env: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    set_needs(monkeypatch, JobResult.FAILURE)
    output = tmp_path / "slack-payload.json"

    notification = main(["--runs", str(tmp_path / "missing.json"), "--output", str(output)])

    assert notification is Notification.FAILED
    assert "::warning::" not in capsys.readouterr().out
    message = SlackMessage.model_validate_json(output.read_text(encoding="utf-8"))
    assert list(button_urls(message)) == ["CI run"]


def test_cli_stays_quiet_on_green_after_green(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, cli_env: Path
) -> None:
    set_needs(monkeypatch, JobResult.SUCCESS)
    runs = write_runs(tmp_path / "runs.json", main_run(43, "failure"), main_run(41, "success"))
    output = tmp_path / "slack-payload.json"

    notification = main(["--runs", str(runs), "--output", str(output)])

    assert notification is None
    assert cli_env.read_text(encoding="utf-8") == "notify=false\n"
    assert not output.exists()


def test_cli_reports_fixed_after_failed_previous_attempt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, cli_env: Path
) -> None:
    set_needs(monkeypatch, JobResult.SUCCESS)
    monkeypatch.setenv("PREVIOUS_ATTEMPT_CONCLUSION", "failure")
    output = tmp_path / "slack-payload.json"

    notification = main(["--output", str(output)])

    assert notification is Notification.FIXED
    assert cli_env.read_text(encoding="utf-8") == "notify=true\n"


def test_cli_test_mode_always_sends(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, cli_env: Path
) -> None:
    set_needs(monkeypatch, JobResult.SUCCESS)
    monkeypatch.setenv("SLACK_TEST", "true")
    output = tmp_path / "slack-payload.json"

    notification = main(["--output", str(output)])

    assert notification is Notification.PASSED
    message = SlackMessage.model_validate_json(output.read_text(encoding="utf-8"))
    assert message.text.startswith("[TEST] ")


def test_cli_treats_unreadable_runs_as_unknown(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    cli_env: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    set_needs(monkeypatch, JobResult.SUCCESS)
    runs = tmp_path / "runs.json"
    runs.write_text('{"message": "Bad credentials"}', encoding="utf-8")

    notification = main(["--runs", str(runs), "--output", str(tmp_path / "payload.json")])

    assert notification is None
    assert "::warning::Unreadable list of previous main runs" in capsys.readouterr().out
    assert cli_env.read_text(encoding="utf-8") == "notify=false\n"


# ------------------------------------------------------------------------ load tests


def load_verdict(*problems: str) -> LoadVerdict:
    stage = StageResult(
        users=40,
        requests=3600,
        failures=0,
        requests_per_second=10.04,
        p95_ms=80,
        generator_cpu_percent=5,
    )
    return LoadVerdict(
        profile=LoadProfile.LOAD,
        status=VerdictStatus.FAILED,
        problems=problems,
        groups=(),
        stages=(stage,),
        max_failure_ratio=0.01,
    )


def test_load_message_shows_the_load_and_its_problems_instead_of_test_totals() -> None:
    report = ReportInfo(load_verdict=load_verdict("order: p95 900 ms, limit 400 ms", "a <b> & c"))

    message = build_message(Notification.FAILED, github_run(), COMMIT, report).to_json()

    assert "*Load test* `load`: failed (40 users, 10.0 requests/s)" in message
    assert "• order: p95 900 ms, limit 400 ms" in message
    assert "a &lt;b&gt; &amp; c" in message
    assert "*Tests*" not in message


def test_load_message_caps_the_number_of_problems() -> None:
    report = ReportInfo(load_verdict=load_verdict(*(f"problem {n}" for n in range(8))))

    message = build_message(Notification.FAILED, github_run(), COMMIT, report).to_json()

    assert "problem 4" in message
    assert "problem 5" not in message
    assert "• and 3 more" in message


@pytest.mark.parametrize("verdict_written", [True, False])
def test_cli_reports_a_failed_load_test(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, verdict_written: bool
) -> None:
    """The message is sent even when the run broke before it had a verdict."""
    for name, value in GITHUB_ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("NEEDS", '{"load": {"result": "failure"}}')
    verdict, output = tmp_path / "verdict.json", tmp_path / "payload.json"
    if verdict_written:
        verdict.write_text(load_verdict("too slow").model_dump_json(), encoding="utf-8")

    notification = main(["--load-verdict", str(verdict), "--output", str(output)])

    assert notification is Notification.FAILED
    assert ("too slow" in output.read_text(encoding="utf-8")) is verdict_written
