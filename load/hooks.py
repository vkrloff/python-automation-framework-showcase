"""Prepares a run, and turns its statistics into a verdict and an exit code."""

from argparse import ArgumentParser
from pathlib import Path

from locust import events
from locust.env import Environment
from requests import RequestException

from framework.api import ProductsClient, RequestsTransport
from framework.config import get_settings
from framework.errors import PreconditionError
from framework.performance import (
    Catalogue,
    LoadProfile,
    LoadRun,
    RequestStats,
    evaluate,
    render_summary,
)
from load.state import RUN

REPORTS_DIR = Path(__file__).parent / "reports"
VERDICT_FILE = "verdict.json"
SUMMARY_FILE = "summary.md"


def register() -> None:
    events.init_command_line_parser.add_listener(add_options)
    events.init.add_listener(select_profile)
    events.test_start.add_listener(load_catalogue)
    events.quitting.add_listener(report_verdict)


def add_options(parser: ArgumentParser, **_: object) -> None:
    # `--profile` is taken: Locust uses it as a label for test runs.
    parser.add_argument(
        "--load-profile",
        type=LoadProfile,
        choices=list(LoadProfile),
        default=LoadProfile.SMOKE,
        help="how many users to run and for how long",
    )


def select_profile(environment: Environment, **_: object) -> None:
    options = environment.parsed_options
    RUN.reset(LoadProfile(options.load_profile) if options else LoadProfile.SMOKE)


def load_catalogue(**_: object) -> None:
    """Read products and stock outside Locust's statistics."""
    try:
        with ProductsClient(get_settings(), RequestsTransport()) as client:
            RUN.catalogue = Catalogue(client.list_products(), client.list_stock())
    except (RequestException, PreconditionError) as error:
        RUN.invalidate(f"could not prepare the test data: {error}")


def report_verdict(environment: Environment, **_: object) -> None:
    runner = environment.runner
    if runner is None:
        return
    run = LoadRun(
        profile=RUN.profile,
        requests=tuple(
            RequestStats(
                name=entry.name,
                requests=entry.num_requests,
                failures=entry.num_failures,
                response_times=entry.response_times,
            )
            for entry in runner.stats.entries.values()
        ),
        stages=tuple(RUN.stages),
        exceptions=tuple(f"{e['msg']} ({e['count']} times)" for e in runner.exceptions.values()),
        invalid_reason=RUN.invalid_reason,
    )
    verdict = evaluate(run)
    summary = render_summary(verdict)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / VERDICT_FILE).write_text(verdict.model_dump_json(indent=2), encoding="utf-8")
    (REPORTS_DIR / SUMMARY_FILE).write_text(summary, encoding="utf-8")
    print(summary)
    environment.process_exit_code = verdict.exit_code
