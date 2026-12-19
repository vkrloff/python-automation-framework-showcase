"""When CI posts to Slack: the run status, the previous run on main, and the notify policy.

Policy for push runs on main (pull requests never notify):
- a failed run always notifies;
- a successful run notifies only when the previous main run failed ("fixed");
- a cancelled run never notifies.

Test mode bypasses the policy: every status is reported.
"""

from collections.abc import Iterable, Mapping
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

MAIN_BRANCH = "main"
PUSH_EVENT = "push"

FAILED_CONCLUSIONS = frozenset({"failure", "timed_out", "startup_failure"})
"""Workflow run conclusions that count as a broken main."""

IGNORED_CONCLUSIONS = frozenset({"cancelled", "skipped"})
"""Conclusions that say nothing about the code: such runs are passed over."""


class JobResult(StrEnum):
    """`needs.<job>.result` of a job the notify job depends on."""

    SUCCESS = "success"
    FAILURE = "failure"
    CANCELLED = "cancelled"
    SKIPPED = "skipped"


class NeededJob(BaseModel):
    """One entry of `toJSON(needs)`; job outputs are ignored."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    result: JobResult


class RunStatus(StrEnum):
    """Overall result of the current workflow run."""

    SUCCESS = "success"
    FAILURE = "failure"
    CANCELLED = "cancelled"


class WorkflowRun(BaseModel):
    """A workflow run as listed by `GET /repos/{repo}/actions/workflows/{id}/runs`."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    id: int
    run_number: int
    status: str
    conclusion: str | None
    event: str
    head_branch: str | None


class WorkflowRuns(BaseModel):
    """The list response; pagination fields are ignored."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    workflow_runs: tuple[WorkflowRun, ...]


class Notification(StrEnum):
    """What the Slack message reports. PASSED and CANCELLED are sent in test mode only."""

    FAILED = "failed"
    FIXED = "fixed"
    PASSED = "passed"
    CANCELLED = "cancelled"


def overall_status(needs: Mapping[str, NeededJob]) -> RunStatus:
    """Failure wins over cancellation; skipped jobs alone do not fail the run."""
    results = {job.result for job in needs.values()}
    if JobResult.FAILURE in results:
        return RunStatus.FAILURE
    if JobResult.CANCELLED in results:
        return RunStatus.CANCELLED
    return RunStatus.SUCCESS


def previous_conclusion(
    runs: Iterable[WorkflowRun],
    current_run_number: int,
    previous_attempt_conclusion: str | None = None,
) -> str | None:
    """Return the conclusion of the main run before the current one, or `None` if unknown.

    A re-run compares with its own previous attempt: that is the run it repairs. Otherwise the
    previous run is the completed push run on main with the highest run number below the current
    one. Run numbers, not completion order, decide, so a newer run that finished first does not
    count.
    """
    if previous_attempt_conclusion:
        return previous_attempt_conclusion
    candidates = [
        run
        for run in runs
        if run.status == "completed"
        and run.event == PUSH_EVENT
        and run.head_branch == MAIN_BRANCH
        and run.run_number < current_run_number
        and run.conclusion is not None
        and run.conclusion not in IGNORED_CONCLUSIONS
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda run: run.run_number).conclusion


def choose_notification(
    status: RunStatus, previous: str | None, *, test_mode: bool = False
) -> Notification | None:
    """Return what to report, or `None` to stay quiet."""
    if test_mode:
        return {
            RunStatus.FAILURE: Notification.FAILED,
            RunStatus.SUCCESS: Notification.PASSED,
            RunStatus.CANCELLED: Notification.CANCELLED,
        }[status]
    if status is RunStatus.FAILURE:
        return Notification.FAILED
    if status is RunStatus.SUCCESS and previous in FAILED_CONCLUSIONS:
        return Notification.FIXED
    return None
