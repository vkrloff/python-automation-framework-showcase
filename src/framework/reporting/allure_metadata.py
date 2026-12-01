"""Write the metadata files Allure reads next to the test results.

- `environment.properties`: what was tested (image, Python, branch, commit)
- `executor.json`: link to the CI run (CI only)
- `categories.json`: rules separating product, infrastructure and test defects
"""

import os
import platform
from importlib import resources
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, TypeAdapter
from pydantic.alias_generators import to_camel
from pydantic_settings import BaseSettings, SettingsConfigDict

CATEGORIES_FILE = "categories.json"
ENVIRONMENT_FILE = "environment.properties"
EXECUTOR_FILE = "executor.json"


class AllureModel(BaseModel):
    """Base for Allure metadata: snake_case in Python, camelCase in the files."""

    model_config = ConfigDict(
        alias_generator=to_camel, validate_by_name=True, extra="forbid", frozen=True
    )


class Category(AllureModel):
    """A defect category. Allure assigns a result to the first category that matches."""

    name: str
    matched_statuses: tuple[Literal["failed", "broken", "passed", "skipped", "unknown"], ...]
    message_regex: str | None = None


class Executor(AllureModel):
    """The CI build that produced the report.

    `reportUrl` is left out on purpose: only the latest report stays published, so history
    entries linking to it would open the wrong report.
    """

    name: str
    type: Literal["github"]
    build_order: int
    build_name: str
    build_url: str


class LaunchSettings(BaseSettings):
    """Launch details that only the caller knows; unset values are left out of the report."""

    model_config = SettingsConfigDict(env_ignore_empty=True, frozen=True)

    juice_shop_image: str | None = None
    git_commit: str | None = None
    """Overrides `GITHUB_SHA`, which is a temporary merge commit on pull requests."""


class GitHubRun(BaseSettings):
    """Default variables of a GitHub Actions run."""

    model_config = SettingsConfigDict(env_prefix="GITHUB_", env_ignore_empty=True, frozen=True)

    server_url: str
    repository: str
    workflow: str
    run_id: int
    run_number: int
    sha: str
    ref_name: str
    head_ref: str | None = None
    """Source branch; set on pull requests only."""

    @classmethod
    def from_environment(cls) -> Self | None:
        """Return the current run, or `None` outside GitHub Actions."""
        return cls() if os.environ.get("GITHUB_ACTIONS") == "true" else None

    @property
    def branch(self) -> str:
        return self.head_ref or self.ref_name

    @property
    def url(self) -> str:
        return f"{self.server_url}/{self.repository}/actions/runs/{self.run_id}"

    def to_executor(self) -> Executor:
        return Executor(
            name="GitHub Actions",
            type="github",
            build_order=self.run_number,
            build_name=f"{self.workflow} #{self.run_number}",
            build_url=self.url,
        )


def load_categories() -> list[Category]:
    """Return the validated defect categories, in matching order."""
    return TypeAdapter(list[Category]).validate_json(_read_categories())


def write_allure_metadata(
    results_dir: Path, launch: LaunchSettings, github_run: GitHubRun | None
) -> None:
    """Write all metadata files into `results_dir`, creating it if needed."""
    results_dir.mkdir(parents=True, exist_ok=True)
    _write(results_dir / CATEGORIES_FILE, _read_categories())
    _write(results_dir / ENVIRONMENT_FILE, _format_environment(launch, github_run))
    if github_run is not None:
        executor = github_run.to_executor()
        _write(results_dir / EXECUTOR_FILE, executor.model_dump_json(by_alias=True, indent=2))


def _read_categories() -> str:
    return resources.files(__package__).joinpath(CATEGORIES_FILE).read_text(encoding="utf-8")


def _format_environment(launch: LaunchSettings, github_run: GitHubRun | None) -> str:
    properties = {
        "JuiceShop.Image": launch.juice_shop_image,
        "Python.Version": platform.python_version(),
        "Git.Branch": github_run.branch if github_run else None,
        "Git.Commit": launch.git_commit or (github_run.sha if github_run else None),
    }
    return "".join(f"{key}={value}\n" for key, value in properties.items() if value)


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
