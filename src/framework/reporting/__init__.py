"""Allure report metadata (environment, executor, defect categories), report totals and lookup
of one test's failure in raw results."""

from framework.reporting.allure_metadata import (
    Category,
    Executor,
    GitHubRun,
    LaunchSettings,
    load_categories,
    write_allure_metadata,
)
from framework.reporting.allure_summary import (
    SUMMARY_FILE,
    AllureStatistic,
    AllureSummary,
    load_statistic,
)

__all__ = [
    "SUMMARY_FILE",
    "AllureStatistic",
    "AllureSummary",
    "Category",
    "Executor",
    "GitHubRun",
    "LaunchSettings",
    "load_categories",
    "load_statistic",
    "write_allure_metadata",
]
