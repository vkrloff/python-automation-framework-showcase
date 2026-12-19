"""CI notifications: the Slack notify policy and the Block Kit message."""

from framework.notifications.policy import (
    JobResult,
    NeededJob,
    Notification,
    RunStatus,
    WorkflowRun,
    WorkflowRuns,
    choose_notification,
    overall_status,
    previous_conclusion,
)
from framework.notifications.slack import (
    CommitInfo,
    ReportInfo,
    SlackMessage,
    build_message,
    escape_mrkdwn,
)

__all__ = [
    "CommitInfo",
    "JobResult",
    "NeededJob",
    "Notification",
    "ReportInfo",
    "RunStatus",
    "SlackMessage",
    "WorkflowRun",
    "WorkflowRuns",
    "build_message",
    "choose_notification",
    "escape_mrkdwn",
    "overall_status",
    "previous_conclusion",
]
