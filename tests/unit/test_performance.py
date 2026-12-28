"""Load profiles, test data, limits and the verdict (no SUT and no Locust needed)."""

import subprocess
import sys

import pytest

from framework.errors import PreconditionError
from framework.models import Product, StockLevel
from framework.performance import LIMITS as COMMITTED_LIMITS
from framework.performance import (
    PROFILES,
    USER_MIX,
    Catalogue,
    EndpointGroup,
    LoadProfile,
    LoadRun,
    ProfileLimits,
    RequestStats,
    StageResult,
    VerdictStatus,
    evaluate,
    p95_limit,
    percentile,
    render_summary,
    saturation_point,
    stage_at,
)
from framework.performance.profiles import USER_STEP
from framework.performance.thresholds import GROUP_OF_REQUEST, MIN_P95_SAMPLES

pytestmark = pytest.mark.unit

SEARCH = "/rest/products/search"
CHECKOUT = "/rest/basket/{basket_id}/checkout"
LIMIT_MS = 200
LIMITS = {
    LoadProfile.LOAD: ProfileLimits(
        max_failure_ratio=0.01, p95_ms=dict.fromkeys(EndpointGroup, LIMIT_MS)
    ),
    LoadProfile.STRESS: ProfileLimits(max_failure_ratio=0.01, p95_ms={}),
}


def stats(name: str, *, time: int = 50, requests: int = 100, failures: int = 0) -> RequestStats:
    return RequestStats(
        name=name, requests=requests, failures=failures, response_times={time: requests}
    )


def load_run(
    *changed: RequestStats,
    profile: LoadProfile = LoadProfile.LOAD,
    exceptions: tuple[str, ...] = (),
    invalid_reason: str | None = None,
) -> LoadRun:
    """A healthy run of every endpoint, with some endpoints replaced."""
    requests = {name: stats(name) for name in GROUP_OF_REQUEST} | {s.name: s for s in changed}
    return LoadRun(
        profile=profile,
        requests=tuple(requests.values()),
        exceptions=exceptions,
        invalid_reason=invalid_reason,
    )


def stage(users: int, requests_per_second: float, cpu: float = 10) -> StageResult:
    return StageResult(
        users=users,
        requests=100,
        failures=0,
        requests_per_second=requests_per_second,
        p95_ms=50,
        generator_cpu_percent=cpu,
    )


def product(product_id: int, name: str = "Apple Juice (1000ml)") -> Product:
    return Product(
        id=product_id, name=name, description="", price=1.0, deluxe_price=1.0, image="a.jpg"
    )


def stock(product_id: int, quantity: int, limit: int | None = None) -> StockLevel:
    return StockLevel(product_id=product_id, quantity=quantity, limit_per_user=limit)


# ------------------------------------------------------------------------ gevent stays out


def test_performance_package_does_not_load_locust() -> None:
    """Importing Locust patches the process with gevent; a fresh process shows who does it."""
    code = (
        "import sys, framework.performance; print({'locust', 'gevent'}.intersection(sys.modules))"
    )

    result = subprocess.run(  # noqa: S603  # fixed command, no outside input
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )

    assert result.stdout.strip() == "set()"


def test_pytest_does_not_load_locust() -> None:
    assert {"locust", "gevent", "pytest_locust.plugin"}.isdisjoint(sys.modules)


# ------------------------------------------------------------------------ profiles


@pytest.mark.parametrize(
    ("elapsed", "users"), [(0, 40), (119.9, 40), (120, 80), (599.9, 200), (600, None)]
)
def test_stress_stage_boundaries(elapsed: float, users: int | None) -> None:
    active = stage_at(LoadProfile.STRESS, elapsed)

    assert (active.users if active else None) == users


@pytest.mark.parametrize("profile", LoadProfile)
def test_every_stage_splits_exactly_by_user_weight(profile: LoadProfile) -> None:
    assert sum(user.weight for user in USER_MIX) == 100
    assert [user.weight * USER_STEP / 100 for user in USER_MIX] == [14, 5, 1]
    assert all(stage.users % USER_STEP == 0 for stage in PROFILES[profile])


@pytest.mark.parametrize("profile", LoadProfile)
def test_every_stage_has_time_to_reach_its_users(profile: LoadProfile) -> None:
    start, users = 0, 0
    for current in PROFILES[profile]:
        ramp_seconds = (current.users - users) / current.spawn_rate
        assert ramp_seconds <= (current.end - start) / 2
        start, users = current.end, current.users


# ------------------------------------------------------------------------ test data


def test_catalogue_uses_only_unlimited_products_with_enough_stock() -> None:
    catalogue = Catalogue(
        [product(1), product(2), product(3)],
        [stock(1, 50), stock(2, 50, limit=5), stock(3, Catalogue.SAFETY_STOCK)],
    )

    assert {catalogue.random_product().id for _ in range(20)} == {1}


def test_catalogue_never_hands_out_the_safety_stock() -> None:
    catalogue = Catalogue(
        [product(1), product(2)],
        [stock(1, Catalogue.SAFETY_STOCK + 2), stock(2, Catalogue.SAFETY_STOCK + 1)],
    )

    assert sorted(catalogue.reserve_unit().id for _ in range(3)) == [1, 1, 2]
    with pytest.raises(PreconditionError, match="restart Juice Shop"):
        catalogue.reserve_unit()


def test_catalogue_without_usable_products_is_a_precondition_error() -> None:
    with pytest.raises(PreconditionError):
        Catalogue([product(1)], [stock(1, 0)])


def test_search_terms_are_plain_words_from_product_names() -> None:
    catalogue = Catalogue([product(1, "O'Saft (1000ml) Best Juice")], [stock(1, 50)])

    assert {catalogue.random_search_term() for _ in range(50)} == {"saft", "best", "juice"}


# ------------------------------------------------------------------------ statistics


@pytest.mark.parametrize(
    ("histogram", "expected"),
    [
        pytest.param({}, None, id="empty"),
        pytest.param({10: 1}, 10, id="single"),
        pytest.param({10: 95, 500: 5}, 10, id="exactly-95-percent"),
        pytest.param({500: 6, 10: 94}, 500, id="just-below-95-percent"),
    ],
)
def test_p95_of_a_histogram(histogram: dict[int, int], expected: int | None) -> None:
    assert percentile(histogram, 0.95) == expected


def test_saturation_is_found_where_throughput_stops_growing() -> None:
    assert saturation_point([stage(40, 10), stage(80, 20), stage(120, 23), stage(160, 23)]) == 120


@pytest.mark.parametrize(
    "stages", [[], [stage(40, 10)], [stage(40, 10), stage(80, 19), stage(120, 28)]]
)
def test_growing_throughput_is_not_saturated(stages: list[StageResult]) -> None:
    assert saturation_point(stages) is None


# ------------------------------------------------------------------------ verdict


def test_healthy_run_passes() -> None:
    verdict = evaluate(load_run(), LIMITS)

    assert (verdict.status, verdict.exit_code, verdict.problems) == (VerdictStatus.PASSED, 0, ())


@pytest.mark.parametrize(("time", "exit_code"), [(LIMIT_MS, 0), (LIMIT_MS + 1, 1)])
def test_p95_limit_is_inclusive(time: int, exit_code: int) -> None:
    run = load_run(*(stats(name, time=time) for name in GROUP_OF_REQUEST))

    assert evaluate(run, LIMITS).exit_code == exit_code


def test_group_p95_comes_from_the_merged_histogram() -> None:
    """One slow endpoint with few requests does not move the p95 of a busy group."""
    run = load_run(stats(SEARCH, requests=1000), stats("/api/Products", time=900, requests=10))

    catalog = next(g for g in evaluate(run, LIMITS).groups if g.group is EndpointGroup.CATALOG)

    assert (catalog.p95_ms, catalog.requests) == (50, 1110)


def test_p95_of_few_requests_is_not_judged() -> None:
    few = MIN_P95_SAMPLES // 2 - 1
    run = load_run(
        stats(CHECKOUT, time=5000, requests=few),
        stats("/rest/track-order/{order_id}", time=5000, requests=few),
    )

    assert evaluate(run, LIMITS).status is VerdictStatus.PASSED


@pytest.mark.parametrize(("failures", "exit_code"), [(2, 0), (3, 1)])
def test_failure_ratio_is_judged_per_group(failures: int, exit_code: int) -> None:
    """Order requests: 200 in total, so the 1 % limit allows two failures."""
    verdict = evaluate(load_run(stats(CHECKOUT, failures=failures)), LIMITS)

    assert verdict.exit_code == exit_code


def test_stress_judges_failures_but_not_response_times() -> None:
    slow = [stats(name, time=9000) for name in GROUP_OF_REQUEST]

    assert evaluate(load_run(*slow, profile=LoadProfile.STRESS), LIMITS).exit_code == 0
    failing = load_run(stats(CHECKOUT, failures=50), profile=LoadProfile.STRESS)
    assert evaluate(failing, LIMITS).exit_code == 1


@pytest.mark.parametrize(
    ("run", "problem"),
    [
        pytest.param(load_run(stats("/rest/basket/7")), "without a group", id="unknown-name"),
        pytest.param(
            load_run(
                stats(CHECKOUT, requests=0), stats("/rest/track-order/{order_id}", requests=0)
            ),
            "order: no requests",
            id="silent-group",
        ),
        pytest.param(load_run(exceptions=("ValidationError",)), "ValidationError", id="exception"),
    ],
)
def test_broken_scenarios_fail_the_run(run: LoadRun, problem: str) -> None:
    verdict = evaluate(run, LIMITS)

    assert verdict.exit_code == 1
    assert len(verdict.problems) == 1
    assert problem in verdict.problems[0]


def test_invalid_run_is_not_reported_as_a_failure_of_the_shop() -> None:
    slow = stats(SEARCH, time=9000)

    verdict = evaluate(load_run(slow, invalid_reason="out of stock"), LIMITS)

    assert (verdict.status, verdict.exit_code) == (VerdictStatus.INVALID, 3)
    assert verdict.problems == ("out of stock",)


@pytest.mark.parametrize(
    ("worst", "floor", "limit"),
    [
        pytest.param(12, 100, 100, id="floor"),
        pytest.param(50, 100, 100, id="equal"),
        pytest.param(103, 100, 210, id="headroom-rounded-up"),
    ],
)
def test_p95_limit_has_headroom_and_a_floor(worst: int, floor: int, limit: int) -> None:
    assert p95_limit(worst, floor) == limit


def test_every_profile_has_the_approved_limits() -> None:
    """A changed limit must show up in review here, not only as a changed baseline value."""
    assert {profile: limits.max_failure_ratio for profile, limits in COMMITTED_LIMITS.items()} == (
        dict.fromkeys(LoadProfile, 0.01)
    )
    assert COMMITTED_LIMITS[LoadProfile.SMOKE].p95_ms == {
        EndpointGroup.CATALOG: 100,
        EndpointGroup.BASKET: 100,
    }
    assert COMMITTED_LIMITS[LoadProfile.LOAD].p95_ms == {
        EndpointGroup.CATALOG: 100,
        EndpointGroup.AUTH: 100,
        EndpointGroup.BASKET: 380,
        EndpointGroup.CHECKOUT_DATA: 100,
        EndpointGroup.ORDER: 400,
    }
    assert COMMITTED_LIMITS[LoadProfile.STRESS].p95_ms == {}


# ------------------------------------------------------------------------ summary


def test_summary_states_problems_load_and_think_time() -> None:
    run = load_run(stats(CHECKOUT, failures=50)).model_copy(update={"stages": (stage(40, 11.2),)})

    text = render_summary(evaluate(run, LIMITS))

    assert "`load`: ❌ failed" in text
    assert "order: 25.00% of requests failed (50 of 200), limit 1.00%" in text
    assert "| 40 | 11.2 |" in text
    assert "AnonymousBrowser 2 to 5 s" in text


@pytest.mark.parametrize(
    ("stages", "note"),
    [
        ((stage(40, 10), stage(80, 20)), "No saturation up to 80 users"),
        ((stage(40, 10), stage(80, 11)), "stopped growing at 80 users"),
        ((stage(40, 10, cpu=95),), "Locust ran out of CPU"),
    ],
)
def test_stress_summary_says_what_limited_the_run(
    stages: tuple[StageResult, ...], note: str
) -> None:
    run = load_run(profile=LoadProfile.STRESS).model_copy(update={"stages": stages})

    assert note in render_summary(evaluate(run, LIMITS))
