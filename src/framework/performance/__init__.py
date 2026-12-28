"""Load test logic that does not need Locust: profiles, test data, limits and the verdict.

Never import `locust` here. Importing it patches the whole process with gevent, which must not
happen in pytest; only the modules in `load/` import it.
"""

from framework.performance.catalogue import Catalogue
from framework.performance.profiles import (
    PROFILES,
    USER_MIX,
    LoadProfile,
    Stage,
    UserBehaviour,
    stage_at,
)
from framework.performance.stats import RequestStats, StageResult, percentile, saturation_point
from framework.performance.summary import render_summary
from framework.performance.thresholds import (
    LIMITS,
    EndpointGroup,
    LoadRun,
    LoadVerdict,
    ProfileLimits,
    VerdictStatus,
    evaluate,
    p95_limit,
)

__all__ = [
    "LIMITS",
    "PROFILES",
    "USER_MIX",
    "Catalogue",
    "EndpointGroup",
    "LoadProfile",
    "LoadRun",
    "LoadVerdict",
    "ProfileLimits",
    "RequestStats",
    "Stage",
    "StageResult",
    "UserBehaviour",
    "VerdictStatus",
    "evaluate",
    "p95_limit",
    "percentile",
    "render_summary",
    "saturation_point",
    "stage_at",
]
