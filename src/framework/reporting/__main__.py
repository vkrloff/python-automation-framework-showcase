"""CLI: `python -m framework.reporting --results-dir allure-results`."""

import argparse
from pathlib import Path

from framework.reporting.allure_metadata import GitHubRun, LaunchSettings, write_allure_metadata


def main() -> None:
    parser = argparse.ArgumentParser(description="Add Allure metadata to a results directory.")
    parser.add_argument("--results-dir", type=Path, default=Path("allure-results"))
    results_dir: Path = parser.parse_args().results_dir
    write_allure_metadata(results_dir, LaunchSettings(), GitHubRun.from_environment())


if __name__ == "__main__":
    main()
