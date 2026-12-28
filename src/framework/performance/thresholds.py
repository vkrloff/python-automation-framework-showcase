"""Limits per endpoint group and the verdict of a load test run."""

from collections.abc import Mapping, Sequence
from enum import StrEnum
from math import ceil

from pydantic import BaseModel, ConfigDict, NonNegativeFloat, NonNegativeInt

from framework.api import AuthClient, BasketClient, CheckoutClient, OrdersClient, ProductsClient
from framework.performance.profiles import LoadProfile
from framework.performance.stats import RequestStats, StageResult, merge_histograms, percentile

P95 = 0.95
P95_HEADROOM = 2
"""A p95 limit is this many times the worst baseline value."""
MIN_P95_SAMPLES = 20
"""With fewer requests, p95 is just the slowest one, so it is reported but not judged."""


class EndpointGroup(StrEnum):
    CATALOG = "catalog"
    AUTH = "auth"
    BASKET = "basket"
    CHECKOUT_DATA = "checkout-data"
    ORDER = "order"


GROUP_OF_REQUEST: dict[str, EndpointGroup] = {
    ProductsClient.PRODUCTS_PATH: EndpointGroup.CATALOG,
    ProductsClient.SEARCH_PATH: EndpointGroup.CATALOG,
    ProductsClient.REVIEWS_PATH: EndpointGroup.CATALOG,
    AuthClient.REGISTER_PATH: EndpointGroup.AUTH,
    AuthClient.LOGIN_PATH: EndpointGroup.AUTH,
    BasketClient.BASKET_PATH: EndpointGroup.BASKET,
    BasketClient.BASKET_ITEMS_PATH: EndpointGroup.BASKET,
    BasketClient.BASKET_ITEM_PATH: EndpointGroup.BASKET,
    CheckoutClient.ADDRESSES_PATH: EndpointGroup.CHECKOUT_DATA,
    CheckoutClient.CARDS_PATH: EndpointGroup.CHECKOUT_DATA,
    CheckoutClient.DELIVERY_METHODS_PATH: EndpointGroup.CHECKOUT_DATA,
    BasketClient.CHECKOUT_PATH: EndpointGroup.ORDER,
    OrdersClient.TRACK_ORDER_PATH: EndpointGroup.ORDER,
}
"""Request name (path template) to group."""


class ProfileLimits(BaseModel):
    model_config = ConfigDict(frozen=True)

    max_failure_ratio: NonNegativeFloat
    """Applied to every group, so a broken checkout cannot hide behind many catalogue requests."""
    p95_ms: dict[EndpointGroup, int]
    """The response times of a group that is not listed are reported, not judged."""


def p95_limit(worst_baseline_ms: int, floor_ms: int) -> int:
    """Limit for a group: the worst baseline p95 with headroom, but never below the floor.

    The floor keeps very fast groups from failing on a few milliseconds of noise. Limits are
    rounded up to 10 ms.
    """
    return max(floor_ms, ceil(worst_baseline_ms * P95_HEADROOM / 10) * 10)


P95_FLOOR_MS = 100
MAX_FAILURE_RATIO = 0.01

WORST_BASELINE_P95_MS: dict[LoadProfile, dict[EndpointGroup, int]] = {
    # The other groups send fewer than MIN_P95_SAMPLES requests in this profile.
    LoadProfile.SMOKE: {EndpointGroup.CATALOG: 46, EndpointGroup.BASKET: 23},
    LoadProfile.LOAD: {
        EndpointGroup.CATALOG: 24,
        EndpointGroup.AUTH: 30,
        EndpointGroup.BASKET: 190,  # one outlier run; the other two had 16 and 17
        EndpointGroup.CHECKOUT_DATA: 20,
        EndpointGroup.ORDER: 200,  # the same outlier run; the other two had 38 and 35
    },
    # Stress looks for the point where response times rise, so they are not judged.
    LoadProfile.STRESS: {},
}
"""The highest of three runs on GitHub runners, 2026-12-28 (ADR 0003). Do not replace these with
local results: the limits are enforced on GitHub runners."""

LIMITS: dict[LoadProfile, ProfileLimits] = {
    profile: ProfileLimits(
        max_failure_ratio=MAX_FAILURE_RATIO,
        p95_ms={group: p95_limit(worst, P95_FLOOR_MS) for group, worst in baseline.items()},
    )
    for profile, baseline in WORST_BASELINE_P95_MS.items()
}


class VerdictStatus(StrEnum):
    PASSED = "passed"
    FAILED = "failed"
    INVALID = "invalid"
    """The run says nothing about the shop: its own precondition did not hold."""


EXIT_CODES = {VerdictStatus.PASSED: 0, VerdictStatus.FAILED: 1, VerdictStatus.INVALID: 3}
"""2 is left out: Locust uses it for its own errors."""


class LoadRun(BaseModel):
    """Everything the verdict is based on."""

    model_config = ConfigDict(frozen=True)

    profile: LoadProfile
    requests: tuple[RequestStats, ...]
    stages: tuple[StageResult, ...] = ()
    exceptions: tuple[str, ...] = ()
    """Unexpected errors in scenarios, such as a response that does not match its model."""
    invalid_reason: str | None = None


class GroupResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    group: EndpointGroup
    requests: NonNegativeInt
    failures: NonNegativeInt
    p95_ms: int | None
    p95_limit_ms: int | None
    """`None` when this group's p95 is not judged."""


class LoadVerdict(BaseModel):
    model_config = ConfigDict(frozen=True)

    profile: LoadProfile
    status: VerdictStatus
    problems: tuple[str, ...]
    """Why the run did not pass."""
    groups: tuple[GroupResult, ...]
    stages: tuple[StageResult, ...]
    max_failure_ratio: NonNegativeFloat

    @property
    def exit_code(self) -> int:
        return EXIT_CODES[self.status]


def evaluate(run: LoadRun, limits: Mapping[LoadProfile, ProfileLimits] = LIMITS) -> LoadVerdict:
    """Judge a run against the limits of its profile, and check that its scenarios worked."""
    profile_limits = limits[run.profile]
    groups = tuple(_group_result(group, run.requests, profile_limits) for group in EndpointGroup)
    if run.invalid_reason is not None:
        status, problems = VerdictStatus.INVALID, [run.invalid_reason]
    else:
        problems = _scenario_problems(run, groups) + _limit_problems(groups, profile_limits)
        status = VerdictStatus.FAILED if problems else VerdictStatus.PASSED
    return LoadVerdict(
        profile=run.profile,
        status=status,
        problems=tuple(problems),
        groups=groups,
        stages=run.stages,
        max_failure_ratio=profile_limits.max_failure_ratio,
    )


def _group_result(
    group: EndpointGroup, requests: Sequence[RequestStats], limits: ProfileLimits
) -> GroupResult:
    members = [stats for stats in requests if GROUP_OF_REQUEST.get(stats.name) is group]
    count = sum(stats.requests for stats in members)
    return GroupResult(
        group=group,
        requests=count,
        failures=sum(stats.failures for stats in members),
        p95_ms=percentile(merge_histograms(stats.response_times for stats in members), P95),
        p95_limit_ms=limits.p95_ms.get(group) if count >= MIN_P95_SAMPLES else None,
    )


def _scenario_problems(run: LoadRun, groups: Sequence[GroupResult]) -> list[str]:
    """Signs that the scenarios did not do their job, so good numbers would mean nothing."""
    unknown = sorted({s.name for s in run.requests if s.name not in GROUP_OF_REQUEST})
    return [
        *(f"request name without a group: {name}" for name in unknown),
        *(f"{result.group}: no requests were sent" for result in groups if result.requests == 0),
        *(f"unexpected error: {error}" for error in run.exceptions),
    ]


def _limit_problems(groups: Sequence[GroupResult], limits: ProfileLimits) -> list[str]:
    problems = []
    for result in groups:
        if result.requests == 0:
            continue
        ratio = result.failures / result.requests
        if ratio > limits.max_failure_ratio:
            problems.append(
                f"{result.group}: {ratio:.2%} of requests failed "
                f"({result.failures} of {result.requests}), limit {limits.max_failure_ratio:.2%}"
            )
        if (
            result.p95_ms is not None
            and result.p95_limit_ms is not None
            and result.p95_ms > result.p95_limit_ms
        ):
            problems.append(
                f"{result.group}: p95 {result.p95_ms} ms, limit {result.p95_limit_ms} ms"
            )
    return problems
