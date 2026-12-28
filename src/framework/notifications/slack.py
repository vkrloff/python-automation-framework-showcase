"""Slack message for a CI run, as Block Kit models.

Only the parts of Block Kit this message uses are modelled. Length limits follow Slack's
documented maximums, so an oversized message fails here instead of being rejected by Slack.
See https://docs.slack.dev/reference/block-kit/blocks.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from framework.notifications.policy import Notification
from framework.performance import LoadVerdict
from framework.reporting import AllureStatistic, GitHubRun

HEADER_MAX_LENGTH = 150
SUBJECT_MAX_LENGTH = 100
"""Commit subjects are cut to this many characters, so a long one does not flood the message."""
SHORT_SHA_LENGTH = 7
TEST_PREFIX = "[TEST] "
MAX_LOAD_PROBLEMS = 5
"""A load test message lists this many problems; the job summary has all of them."""


class SlackModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PlainText(SlackModel):
    type: Literal["plain_text"] = "plain_text"
    text: str = Field(min_length=1, max_length=3000)
    emoji: bool = True


class Mrkdwn(SlackModel):
    type: Literal["mrkdwn"] = "mrkdwn"
    text: str = Field(min_length=1, max_length=3000)


class HeaderText(PlainText):
    text: str = Field(min_length=1, max_length=HEADER_MAX_LENGTH)


class HeaderBlock(SlackModel):
    type: Literal["header"] = "header"
    text: HeaderText


class SectionBlock(SlackModel):
    """A text section; `fields` render as a two-column grid."""

    type: Literal["section"] = "section"
    text: Mrkdwn | None = None
    fields: tuple[Mrkdwn, ...] | None = Field(default=None, max_length=10)


class ButtonText(PlainText):
    text: str = Field(min_length=1, max_length=75)


class ButtonElement(SlackModel):
    type: Literal["button"] = "button"
    text: ButtonText
    url: str = Field(max_length=3000)
    style: Literal["primary", "danger"] | None = None


class ActionsBlock(SlackModel):
    type: Literal["actions"] = "actions"
    elements: tuple[ButtonElement, ...] = Field(min_length=1, max_length=25)


Block = Annotated[HeaderBlock | SectionBlock | ActionsBlock, Field(discriminator="type")]


class SlackMessage(SlackModel):
    """An incoming webhook payload. `text` is the fallback shown in push notifications."""

    text: str = Field(min_length=1)
    blocks: tuple[Block, ...] = Field(min_length=1, max_length=50)

    def to_json(self) -> str:
        return self.model_dump_json(exclude_none=True, indent=2)


class CommitInfo(SlackModel):
    sha: str = Field(min_length=SHORT_SHA_LENGTH)
    subject: str
    author: str

    @property
    def short_sha(self) -> str:
        return self.sha[:SHORT_SHA_LENGTH]


class ReportInfo(SlackModel):
    """What this run knows about its results; every part can be missing."""

    statistic: AllureStatistic | None = None
    """Totals of the generated report; `None` when no report was generated."""
    url: str | None = None
    """The published report; `None` when this run did not deploy one."""
    load_verdict: LoadVerdict | None = None
    """Set for load test runs, which have no Allure report."""


_HEADLINES: dict[Notification, tuple[str, str]] = {
    Notification.FAILED: (":x:", "failed"),
    Notification.FIXED: (":white_check_mark:", "fixed"),
    Notification.PASSED: (":white_check_mark:", "passed"),
    Notification.CANCELLED: (":no_entry_sign:", "cancelled"),
}


def escape_mrkdwn(text: str) -> str:
    """Escape the characters Slack treats as control characters in mrkdwn."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def shorten(text: str, limit: int) -> str:
    """Return the first line of `text`, cut to `limit` characters with an ellipsis."""
    first_line = text.strip().split("\n", maxsplit=1)[0].strip()
    return first_line if len(first_line) <= limit else first_line[: limit - 1].rstrip() + "…"


def build_message(
    notification: Notification,
    run: GitHubRun,
    commit: CommitInfo,
    report: ReportInfo,
    *,
    test_mode: bool = False,
) -> SlackMessage:
    """Build the message: headline, run facts, test totals and links."""
    emoji, verb = _HEADLINES[notification]
    prefix = TEST_PREFIX if test_mode else ""
    subject = shorten(commit.subject, SUBJECT_MAX_LENGTH) or "(no commit message)"
    headline = f"{run.workflow} {verb} on {run.branch}"
    header = shorten(f"{prefix}{emoji} {headline}", HEADER_MAX_LENGTH)

    return SlackMessage(
        text=escape_mrkdwn(f"{prefix}{headline}: {commit.short_sha} {subject}"),
        blocks=(
            HeaderBlock(text=HeaderText(text=header)),
            SectionBlock(fields=_run_fields(run, commit, subject)),
            SectionBlock(text=Mrkdwn(text=_results_text(report))),
            ActionsBlock(elements=_buttons(notification, run, report.url)),
        ),
    )


def _run_fields(run: GitHubRun, commit: CommitInfo, subject: str) -> tuple[Mrkdwn, ...]:
    commit_url = f"{run.server_url}/{run.repository}/commit/{commit.sha}"
    return (
        Mrkdwn(text=f"*Workflow*\n{escape_mrkdwn(run.workflow)} #{run.run_number}"),
        Mrkdwn(text=f"*Branch*\n`{escape_mrkdwn(run.branch)}`"),
        Mrkdwn(text=f"*Commit*\n<{commit_url}|`{commit.short_sha}`> {escape_mrkdwn(subject)}"),
        Mrkdwn(text=f"*Author*\n{escape_mrkdwn(commit.author) or 'unknown'}"),
    )


def _results_text(report: ReportInfo) -> str:
    if report.load_verdict is not None:
        return _load_text(report.load_verdict)
    return _tests_line(report.statistic)


def _load_text(verdict: LoadVerdict) -> str:
    lines = [f"*Load test* `{verdict.profile}`: {verdict.status}"]
    if verdict.stages:
        peak = max(verdict.stages, key=lambda stage: stage.users)
        lines[0] += f" ({peak.users} users, {peak.requests_per_second:.1f} requests/s)"
    problems = verdict.problems[:MAX_LOAD_PROBLEMS]
    lines += [f"• {escape_mrkdwn(shorten(problem, SUBJECT_MAX_LENGTH))}" for problem in problems]
    if len(verdict.problems) > len(problems):
        lines.append(f"• and {len(verdict.problems) - len(problems)} more")
    return "\n".join(lines)


def _tests_line(statistic: AllureStatistic | None) -> str:
    if statistic is None:
        return "*Tests*\nNo test report for this run."
    counts = (
        f":white_check_mark: {statistic.passed} passed",
        f":x: {statistic.failed} failed",
        f":warning: {statistic.broken} broken",
        f":fast_forward: {statistic.skipped} skipped",
    )
    return f"*Tests* ({statistic.total} total)\n" + "   ".join(counts)


def _buttons(
    notification: Notification, run: GitHubRun, report_url: str | None
) -> tuple[ButtonElement, ...]:
    style: Literal["danger"] | None = "danger" if notification is Notification.FAILED else None
    buttons = [ButtonElement(text=ButtonText(text="CI run"), url=run.url, style=style)]
    if report_url:
        buttons.append(ButtonElement(text=ButtonText(text="Allure report"), url=report_url))
    return tuple(buttons)
