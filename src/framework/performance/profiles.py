"""Who the virtual users are, how long they think, and how many of them each profile runs."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, PositiveFloat, PositiveInt


class LoadProfile(StrEnum):
    SMOKE = "smoke"
    """Do the scenarios work under a little concurrency?"""
    LOAD = "load"
    """Does the shop stay within its limits at the expected load?"""
    STRESS = "stress"
    """Where does throughput stop growing?"""


class UserBehaviour(BaseModel):
    """One kind of virtual user.

    The think time is part of the load: N users with a pause of T seconds send about N / T requests
    per second, so a user count means nothing without it. The pauses are assumptions, not measured
    behaviour. Changing them changes the load and invalidates the limits.
    """

    model_config = ConfigDict(frozen=True)

    name: str
    weight: PositiveInt
    """Share of all users, in percent."""
    min_wait: PositiveFloat
    max_wait: PositiveFloat
    """The pause after each step is random between `min_wait` and `max_wait` seconds."""


ANONYMOUS_BROWSER = UserBehaviour(name="AnonymousBrowser", weight=70, min_wait=2, max_wait=5)
"""Skims lists and search results."""
SHOPPER = UserBehaviour(name="Shopper", weight=25, min_wait=3, max_wait=7)
"""Reads and compares before acting."""
CHECKOUT_CUSTOMER = UserBehaviour(name="CheckoutCustomer", weight=5, min_wait=4, max_wait=8)
"""Checks every checkout step."""

USER_MIX = (ANONYMOUS_BROWSER, SHOPPER, CHECKOUT_CUSTOMER)

USER_STEP = 20
"""The smallest user count that splits exactly by weight (14 / 5 / 1).

Profiles use multiples of it. With fewer users the checkout customer might not run at all.
"""


class Stage(BaseModel):
    """Hold `users` until `end` seconds after the start of the test."""

    model_config = ConfigDict(frozen=True)

    end: PositiveInt
    users: PositiveInt
    spawn_rate: PositiveFloat
    """Users started per second until `users` is reached."""


PROFILES: dict[LoadProfile, tuple[Stage, ...]] = {
    LoadProfile.SMOKE: (Stage(end=60, users=20, spawn_rate=4),),
    # One minute to start 40 users, then five minutes at full load.
    LoadProfile.LOAD: (Stage(end=360, users=40, spawn_rate=40 / 60),),
    LoadProfile.STRESS: tuple(
        Stage(end=120 * step, users=40 * step, spawn_rate=4) for step in range(1, 6)
    ),
}


def stage_at(profile: LoadProfile, elapsed: float) -> Stage | None:
    """The stage that is active `elapsed` seconds after the start; `None` when the test is over."""
    return next((stage for stage in PROFILES[profile] if elapsed < stage.end), None)
