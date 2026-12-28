"""Runs the stages of the chosen profile."""

from locust import LoadTestShape

from framework.performance import stage_at
from load.state import RUN


class ProfileShape(LoadTestShape):
    """The user count over time; the profile comes from `--load-profile`."""

    def tick(self) -> tuple[int, float] | None:
        if self.runner is None:
            return None
        elapsed: float = self.get_run_time()  # type: ignore[no-untyped-call]  # not annotated in Locust
        stage = None if RUN.invalid_reason else stage_at(RUN.profile, elapsed)
        RUN.observe(stage, elapsed, self.runner.stats, self.runner.current_cpu_usage)
        return None if stage is None else (stage.users, stage.spawn_rate)
