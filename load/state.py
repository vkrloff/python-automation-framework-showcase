"""What one load test run shares between its users, its shape and its hooks.

Locust runs everything in one process and one thread, so plain attributes are safe.
"""

from collections import Counter
from dataclasses import dataclass, field

from locust.stats import RequestStats as LocustStats

from framework.performance import Catalogue, LoadProfile, Stage, StageResult, percentile


@dataclass(frozen=True, slots=True)
class _Snapshot:
    elapsed: float
    requests: int
    failures: int
    response_times: Counter[int]


@dataclass
class RunState:
    profile: LoadProfile = LoadProfile.SMOKE
    invalid_reason: str | None = None
    stages: list[StageResult] = field(default_factory=list)
    _catalogue: Catalogue | None = None
    _stage: Stage | None = None
    _stage_start: _Snapshot | None = None
    _stage_cpu: float = 0.0

    def reset(self, profile: LoadProfile) -> None:
        self.__init__(profile=profile)  # type: ignore[misc]  # back to the defaults, on purpose

    @property
    def catalogue(self) -> Catalogue:
        if self._catalogue is None:
            msg = "the catalogue is loaded when the test starts"
            raise RuntimeError(msg)
        return self._catalogue

    @catalogue.setter
    def catalogue(self, catalogue: Catalogue) -> None:
        self._catalogue = catalogue

    def invalidate(self, reason: str) -> None:
        """End the run as invalid: it cannot say anything about the shop. The first reason wins."""
        self.invalid_reason = self.invalid_reason or reason

    def observe(self, stage: Stage | None, elapsed: float, stats: LocustStats, cpu: float) -> None:
        """Called on every tick; closes the books on a stage when the next one starts."""
        self._stage_cpu = max(self._stage_cpu, cpu)
        if stage == self._stage:
            return
        now = _Snapshot(
            elapsed=elapsed,
            requests=stats.total.num_requests,
            failures=stats.total.num_failures,
            response_times=Counter(stats.total.response_times),
        )
        if self._stage is not None and self._stage_start is not None:
            start = self._stage_start
            requests = now.requests - start.requests
            self.stages.append(
                StageResult(
                    users=self._stage.users,
                    requests=requests,
                    failures=now.failures - start.failures,
                    requests_per_second=requests / (now.elapsed - start.elapsed),
                    p95_ms=percentile(now.response_times - start.response_times, 0.95),
                    generator_cpu_percent=self._stage_cpu,
                )
            )
        self._stage, self._stage_start, self._stage_cpu = stage, now, 0.0


RUN = RunState()
