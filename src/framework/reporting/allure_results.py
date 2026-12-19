"""Find one test's result in raw Allure results and summarize the failure for a bug report.

Reads the files allure-pytest writes (`*-result.json`, attachments) and the launch metadata
written by `framework.reporting` (`environment.properties`, `executor.json`). Used by the
`/file-jira-bug` Claude Code skill through `python -m framework.reporting.find_failure`.
"""

from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from hashlib import sha1
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from framework.reporting.allure_metadata import ENVIRONMENT_FILE, EXECUTOR_FILE, Executor

RESULT_GLOB = "*-result.json"
FAILED_STATUSES = frozenset({"failed", "broken"})
FINGERPRINT_LABEL_PREFIX = "ci-test-"
TEXT_MEDIA_TYPES = frozenset({"text/plain", "application/json"})
DEFAULT_TEXT_LIMIT = 4000

Status = Literal["failed", "broken", "passed", "skipped", "unknown"]


class _AllureFile(BaseModel):
    """Base for files written by allure-pytest: camelCase keys, unknown keys ignored."""

    model_config = ConfigDict(
        alias_generator=to_camel, validate_by_name=True, extra="ignore", frozen=True
    )


class AllureAttachment(_AllureFile):
    name: str
    source: str
    type: str | None = None


class AllureParameter(_AllureFile):
    name: str
    value: str


class AllureStatusDetails(_AllureFile):
    message: str | None = None
    trace: str | None = None


class AllureStep(_AllureFile):
    name: str
    status: Status | None = None
    status_details: AllureStatusDetails | None = None
    steps: tuple["AllureStep", ...] = ()
    attachments: tuple[AllureAttachment, ...] = ()


class AllureResult(_AllureFile):
    """One `*-result.json` file: a single execution of one test."""

    uuid: str
    name: str
    full_name: str
    status: Status
    status_details: AllureStatusDetails | None = None
    steps: tuple[AllureStep, ...] = ()
    attachments: tuple[AllureAttachment, ...] = ()
    parameters: tuple[AllureParameter, ...] = ()
    title_path: tuple[str, ...] = ()
    test_case_id: str | None = None
    history_id: str | None = None
    start: int | None = None
    stop: int | None = None

    @property
    def function_name(self) -> str:
        """The test function, without class, module or parameters."""
        return self.full_name.rpartition("#")[2]

    @property
    def nodeid(self) -> str:
        """The pytest node id, e.g. `tests/api/test_auth.py::TestLogin::test_ok[admin]`.

        Rebuilt from `titlePath` (path segments, then class names) and the name. With
        `@allure.title` the name is the title, so only the function name is used then.
        """
        file_end = next(
            (i for i, part in enumerate(self.title_path) if part.endswith(".py")),
            len(self.title_path) - 1,
        )
        path = "/".join(self.title_path[: file_end + 1])
        classes = self.title_path[file_end + 1 :]
        item = self.name if self.name.startswith(self.function_name) else self.function_name
        return "::".join([path, *classes, item])

    @property
    def fingerprint_label(self) -> str:
        """A Jira label that is the same for every run and parameter set of this test."""
        digest = self.test_case_id or sha1(self.full_name.encode()).hexdigest()  # noqa: S324 - an id, not security
        return f"{FINGERPRINT_LABEL_PREFIX}{digest[:12]}"


class StepLine(BaseModel):
    """One step of the flattened step tree; `depth` 0 is a top-level step."""

    model_config = ConfigDict(frozen=True)

    depth: int
    name: str
    status: Status | None
    message: str | None = None


class AttachmentFile(BaseModel):
    """An attachment on disk; `step` is the step it belongs to, `None` for the test itself."""

    model_config = ConfigDict(frozen=True)

    name: str
    media_type: str | None
    path: Path
    step: str | None
    text: str | None = None
    """The content of a text attachment (curl, request, response), clipped."""


class FailureReport(BaseModel):
    """Everything a bug report needs about one failed test, ready to be dumped as JSON."""

    model_config = ConfigDict(frozen=True)

    nodeid: str
    full_name: str
    name: str
    status: Status
    fingerprint_label: str
    message: str | None
    trace: str | None
    parameters: tuple[AllureParameter, ...]
    steps: tuple[StepLine, ...]
    attachments: tuple[AttachmentFile, ...]
    environment: dict[str, str]
    executor: Executor | None
    started_at: datetime | None
    results_dir: Path


class ResultLookupError(Exception):
    """The test could not be resolved to exactly one failed result."""


class NoMatchingResultError(ResultLookupError):
    def __init__(self, query: str, failed_in_run: Iterable[str]) -> None:
        self.failed_in_run = sorted(set(failed_in_run))
        listed = "\n".join(f"  {nodeid}" for nodeid in self.failed_in_run) or "  (none)"
        super().__init__(f"no result for {query!r}; tests that failed in this run:\n{listed}")


class AmbiguousResultError(ResultLookupError):
    def __init__(self, query: str, candidates: Iterable[str]) -> None:
        self.candidates = sorted(set(candidates))
        listed = "\n".join(f"  {candidate}" for candidate in self.candidates)
        super().__init__(f"{query!r} matches several failed tests; pass one node id:\n{listed}")


class TestDidNotFailError(ResultLookupError):
    __test__ = False  # not a pytest test class, despite the name


def load_results(results_dir: Path) -> Iterator[tuple[Path, AllureResult]]:
    """Yield every result under `results_dir` (any depth, e.g. one folder per CI artifact)."""
    for path in sorted(results_dir.rglob(RESULT_GLOB)):
        yield path, AllureResult.model_validate_json(path.read_text(encoding="utf-8"))


def matches(result: AllureResult, query: str) -> bool:
    """Whether `query` (a node id, full name, function name or name with parameters) names it."""
    query = query.strip()
    if "::" in query:
        return query in {result.nodeid, result.nodeid.partition("[")[0]}
    return query in {result.name, result.function_name, result.full_name}


def find_failed_result(results_dir: Path, query: str) -> tuple[Path, AllureResult]:
    """Return the latest failed or broken execution of the one test that `query` names."""
    loaded = list(load_results(results_dir))
    found = [(path, result) for path, result in loaded if matches(result, query)]
    failed = [(path, result) for path, result in found if result.status in FAILED_STATUSES]
    if not found:
        failed_in_run = (result.nodeid for _, result in loaded if result.status in FAILED_STATUSES)
        raise NoMatchingResultError(query, failed_in_run)
    if not failed:
        statuses = ", ".join(sorted({result.status for _, result in found}))
        msg = f"{query!r} did not fail in this run (status: {statuses})"
        raise TestDidNotFailError(msg)
    nodeids = {result.nodeid for _, result in failed}
    if len(nodeids) > 1:
        raise AmbiguousResultError(query, nodeids)
    return max(failed, key=lambda item: item[1].stop or 0)  # a retried test: its last attempt


def build_report(
    result_path: Path, result: AllureResult, results_dir: Path, text_limit: int = DEFAULT_TEXT_LIMIT
) -> FailureReport:
    """Summarize `result`, with launch metadata found anywhere under `results_dir`."""
    folder = result_path.parent
    details = result.status_details or AllureStatusDetails()
    return FailureReport(
        nodeid=result.nodeid,
        full_name=result.full_name,
        name=result.name,
        status=result.status,
        fingerprint_label=result.fingerprint_label,
        message=clip(details.message, text_limit),
        trace=clip(details.trace, text_limit),
        parameters=result.parameters,
        steps=tuple(_flatten(result.steps, depth=0, text_limit=text_limit)),
        attachments=tuple(_attachments(result, folder, text_limit)),
        environment=_read_environment(results_dir),
        executor=_read_executor(results_dir),
        started_at=datetime.fromtimestamp(result.start / 1000, tz=UTC) if result.start else None,
        results_dir=folder,
    )


def clip(text: str | None, limit: int) -> str | None:
    """Cut `text` to `limit` characters, saying how much was left out."""
    if text is None or len(text) <= limit:
        return text
    return f"{text[:limit]}\n... [{len(text) - limit} more characters]"


def _flatten(steps: Iterable[AllureStep], depth: int, text_limit: int) -> Iterator[StepLine]:
    for step in steps:
        message = step.status_details.message if step.status_details else None
        yield StepLine(
            depth=depth, name=step.name, status=step.status, message=clip(message, text_limit)
        )
        yield from _flatten(step.steps, depth + 1, text_limit)


def _attachments(result: AllureResult, folder: Path, text_limit: int) -> Iterator[AttachmentFile]:
    def walk(steps: Iterable[AllureStep]) -> Iterator[tuple[str | None, AllureAttachment]]:
        for step in steps:
            yield from ((step.name, attachment) for attachment in step.attachments)
            yield from walk(step.steps)

    owned = [*((None, attachment) for attachment in result.attachments), *walk(result.steps)]
    for step, attachment in owned:
        path = folder / attachment.source
        text = None
        if attachment.type in TEXT_MEDIA_TYPES and path.is_file():
            text = clip(path.read_text(encoding="utf-8", errors="replace"), text_limit)
        yield AttachmentFile(
            name=attachment.name, media_type=attachment.type, path=path, step=step, text=text
        )


def _read_environment(results_dir: Path) -> dict[str, str]:
    path = next(results_dir.rglob(ENVIRONMENT_FILE), None)
    if path is None:
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    pairs = (line.partition("=") for line in lines if "=" in line)
    return {key.strip(): value.strip() for key, _, value in pairs}


def _read_executor(results_dir: Path) -> Executor | None:
    path = next(results_dir.rglob(EXECUTOR_FILE), None)
    return Executor.model_validate_json(path.read_text(encoding="utf-8")) if path else None
