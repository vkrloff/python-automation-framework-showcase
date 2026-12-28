"""Decide whether a CI run posts to Slack and, if so, write the message payload.

Inputs come from the environment of the notify job (see `ci.yml` and `load.yml` in
`.github/workflows`) and from files: the Allure report summary or the load test verdict, and the
list of recent main runs from the GitHub API.
Results go to `$GITHUB_OUTPUT` as `notify=true|false`; the payload goes to `--output`.
"""

import argparse
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from framework.notifications.policy import (
    NeededJob,
    Notification,
    RunStatus,
    WorkflowRun,
    WorkflowRuns,
    choose_notification,
    overall_status,
    previous_conclusion,
)
from framework.notifications.slack import CommitInfo, ReportInfo, build_message
from framework.performance import LoadVerdict
from framework.reporting import AllureStatistic, GitHubRun, load_statistic


class NotificationSettings(BaseSettings):
    """Environment of the notify job; empty variables count as unset."""

    model_config = SettingsConfigDict(env_ignore_empty=True, frozen=True)

    needs: dict[str, NeededJob]
    """`toJSON(needs)`: the results of the jobs the notify job waits for."""
    previous_attempt_conclusion: str | None = None
    """Set on a re-run: the conclusion of this run's previous attempt."""
    slack_test: bool = False
    """Test mode: report every result, prefixed with [TEST]."""
    commit_subject: str = ""
    commit_author: str = ""
    report_url: str | None = None
    """URL of the published Allure report; unset when this run did not deploy one."""
    github_output: Path | None = None


def main(argv: Sequence[str] | None = None) -> Notification | None:
    """Run the CLI; returns the notification for callers and tests."""
    args = _parse_args(argv)
    settings = NotificationSettings()
    run = GitHubRun()

    status = overall_status(settings.needs)
    # Only a green run depends on the previous one (fixed or not).
    previous = None
    if status is RunStatus.SUCCESS and not settings.slack_test:
        runs = _load_runs(args.runs)
        previous = previous_conclusion(runs, run.run_number, settings.previous_attempt_conclusion)
    notification = choose_notification(status, previous, test_mode=settings.slack_test)

    if notification is None:
        print(f"::notice::No Slack notification: {_quiet_reason(status, previous)}")
        _write_output(settings.github_output, notify=False)
        return None

    message = build_message(
        notification,
        run,
        CommitInfo(sha=run.sha, subject=settings.commit_subject, author=settings.commit_author),
        ReportInfo(
            statistic=_load_statistic(args.summary),
            url=settings.report_url,
            load_verdict=_load_verdict(args.load_verdict),
        ),
        test_mode=settings.slack_test,
    )
    args.output.write_text(message.to_json(), encoding="utf-8")
    print(f"Slack message ({notification}): {message.text}")
    _write_output(settings.github_output, notify=True)
    return notification


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the Slack message for a CI run.")
    parser.add_argument(
        "--summary", type=Path, help="widgets/summary.json of the Allure report, if one was built"
    )
    parser.add_argument(
        "--load-verdict", type=Path, help="verdict.json of a load test run, if one was written"
    )
    parser.add_argument(
        "--runs", type=Path, help="GitHub API list of recent completed main runs (JSON)"
    )
    parser.add_argument("--output", type=Path, default=Path("slack-payload.json"))
    return parser.parse_args(argv)


def _quiet_reason(status: RunStatus, previous: str | None) -> str:
    if status is RunStatus.CANCELLED:
        return "the run was cancelled"
    return f"the run passed and the previous main run's result was {previous or 'unknown'}"


def _load_statistic(path: Path | None) -> AllureStatistic | None:
    if path is None or not path.is_file():
        print("No Allure summary: the message says there is no test report")
        return None
    return load_statistic(path)


def _load_verdict(path: Path | None) -> LoadVerdict | None:
    if path is None:
        return None
    if not path.is_file():
        print("::warning::No load test verdict: the run stopped before Locust could write one")
        return None
    return LoadVerdict.model_validate_json(path.read_text(encoding="utf-8"))


def _load_runs(path: Path | None) -> tuple[WorkflowRun, ...]:
    """Return recent runs; an unreadable list only makes the previous result unknown."""
    if path is None:
        return ()
    if not path.is_file():
        print("::warning::No list of previous main runs: a fixed main cannot be detected")
        return ()
    try:
        return WorkflowRuns.model_validate_json(path.read_text(encoding="utf-8")).workflow_runs
    except ValidationError as error:
        print(f"::warning::Unreadable list of previous main runs: {error.error_count()} errors")
        return ()


def _write_output(github_output: Path | None, *, notify: bool) -> None:
    if github_output is None:
        return
    with github_output.open("a", encoding="utf-8") as output:
        output.write(f"notify={str(notify).lower()}\n")
