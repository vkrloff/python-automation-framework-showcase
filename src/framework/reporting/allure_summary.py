"""Test totals of a generated Allure report (`allure-report/widgets/summary.json`)."""

from pathlib import Path

from pydantic import BaseModel, ConfigDict, NonNegativeInt

SUMMARY_FILE = Path("widgets") / "summary.json"
"""Location of the summary inside a generated report directory."""


class AllureStatistic(BaseModel):
    """Result counts of one launch, by Allure status."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    passed: NonNegativeInt
    failed: NonNegativeInt
    broken: NonNegativeInt
    skipped: NonNegativeInt
    unknown: NonNegativeInt
    total: NonNegativeInt


class AllureSummary(BaseModel):
    """The summary widget; only the statistic is used, the rest (name, time) is ignored."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    statistic: AllureStatistic


def load_statistic(path: Path) -> AllureStatistic:
    """Read the statistic from a `summary.json` file."""
    return AllureSummary.model_validate_json(path.read_text(encoding="utf-8")).statistic
