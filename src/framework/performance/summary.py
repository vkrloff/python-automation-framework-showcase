"""The verdict as Markdown, for the console and the GitHub job summary."""

from framework.performance.profiles import USER_MIX, LoadProfile
from framework.performance.stats import saturation_point
from framework.performance.thresholds import GroupResult, LoadVerdict, VerdictStatus

BUSY_GENERATOR_PERCENT = 90
"""Above this CPU use Locust itself slows down, so its response times cannot be trusted."""

_HEADLINES = {
    VerdictStatus.PASSED: "✅ passed",
    VerdictStatus.FAILED: "❌ failed",
    VerdictStatus.INVALID: "⚠️ invalid run",
}


def render_summary(verdict: LoadVerdict) -> str:
    lines = [f"## Load test `{verdict.profile}`: {_HEADLINES[verdict.status]}", ""]
    if verdict.problems:
        lines += [*(f"- {problem}" for problem in verdict.problems), ""]
    lines += _notes(verdict)
    lines += [
        "| Group | Requests | Failed | p95, ms | Limit, ms |",
        "|---|---:|---:|---:|---:|",
        *(_group_row(result) for result in verdict.groups),
        "",
        "| Users | Requests/s | Failed | p95, ms | Locust CPU, max |",
        "|---:|---:|---:|---:|---:|",
        *(
            f"| {stage.users} | {stage.requests_per_second:.1f} | {stage.failures} "
            f"| {_or_dash(stage.p95_ms)} | {stage.generator_cpu_percent:.0f} % |"
            for stage in verdict.stages
        ),
        "",
        f"Think time after each step: {_think_times()}.",
        "",
    ]
    return "\n".join(lines)


def _notes(verdict: LoadVerdict) -> list[str]:
    notes = []
    if verdict.max_failure_ratio is None:
        notes.append("This profile has no limits yet: only broken scenarios fail it.")
    if verdict.stages and verdict.profile is LoadProfile.STRESS:
        point = saturation_point(verdict.stages)
        most = max(stage.users for stage in verdict.stages)
        notes.append(
            f"No saturation up to {most} users at this think time."
            if point is None
            else f"Throughput stopped growing at {point} users."
        )
    if any(stage.generator_cpu_percent > BUSY_GENERATOR_PERCENT for stage in verdict.stages):
        notes.append(
            "**Locust ran out of CPU**, so response times include its own delay "
            "and say little about the shop."
        )
    return [line for note in notes for line in (note, "")]


def _group_row(result: GroupResult) -> str:
    limit = "not judged" if result.p95_limit_ms is None else str(result.p95_limit_ms)
    return (
        f"| {result.group} | {result.requests} | {result.failures} "
        f"| {_or_dash(result.p95_ms)} | {limit} |"
    )


def _think_times() -> str:
    return ", ".join(f"{user.name} {user.min_wait:g} to {user.max_wait:g} s" for user in USER_MIX)


def _or_dash(value: int | None) -> str:
    return "-" if value is None else str(value)
