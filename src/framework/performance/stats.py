"""Request statistics: percentiles over histograms, and where throughput stops growing."""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from itertools import pairwise
from math import ceil

from pydantic import BaseModel, ConfigDict, NonNegativeFloat, NonNegativeInt, PositiveInt


class RequestStats(BaseModel):
    """Results of all requests with one name."""

    model_config = ConfigDict(frozen=True)

    name: str
    requests: NonNegativeInt
    failures: NonNegativeInt
    response_times: dict[int, int]
    """How many requests took how many milliseconds. Locust rounds times above 100 ms to two
    significant digits."""


class StageResult(BaseModel):
    """What was measured while one stage of a profile was active."""

    model_config = ConfigDict(frozen=True)

    users: PositiveInt
    requests: NonNegativeInt
    failures: NonNegativeInt
    requests_per_second: NonNegativeFloat
    p95_ms: int | None
    generator_cpu_percent: NonNegativeFloat
    """Highest CPU use of the Locust process; near 100 the generator itself is the bottleneck."""


def merge_histograms(histograms: Iterable[Mapping[int, int]]) -> dict[int, int]:
    """Add histograms up. Percentiles of the sum are exact; an average of percentiles is not."""
    total: Counter[int] = Counter()
    for histogram in histograms:
        total.update(histogram)
    return dict(total)


def percentile(response_times: Mapping[int, int], share: float) -> int | None:
    """The time within which `share` (0 to 1) of requests finished (nearest rank)."""
    count = sum(response_times.values())
    if count == 0:
        return None
    rank = max(1, ceil(round(share * count, 9)))
    seen = 0
    for time in sorted(response_times):
        seen += response_times[time]
        if seen >= rank:
            return time
    raise AssertionError("unreachable: the rank never exceeds the count")


def saturation_point(stages: Sequence[StageResult]) -> int | None:
    """The user count at which throughput had stopped growing, or `None` if it never did.

    Users with a fixed think time send proportionally more requests as long as the shop keeps up.
    A stage counts as saturated when it added less than half of the throughput that its extra
    users should have added, judged by the first stage.
    """
    if not stages:
        return None
    per_user = stages[0].requests_per_second / stages[0].users
    for previous, current in pairwise(stages):
        expected_gain = per_user * (current.users - previous.users)
        gain = current.requests_per_second - previous.requests_per_second
        if gain < expected_gain / 2:
            return current.users
    return None
