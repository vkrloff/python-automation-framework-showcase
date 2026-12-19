"""CLI: `python -m framework.reporting.find_failure --results-dir DIR --test NODEID_OR_NAME`.

Prints the failure of one test as JSON (`FailureReport`) for the `/file-jira-bug` skill.
Exit codes: 0 found, 2 no such test, 3 several tests match (candidates on stderr), 4 not failed.
"""

import argparse
import sys
from pathlib import Path

from framework.reporting.allure_results import (
    DEFAULT_TEXT_LIMIT,
    AmbiguousResultError,
    NoMatchingResultError,
    ResultLookupError,
    TestDidNotFailError,
    build_report,
    find_failed_result,
)

EXIT_CODES: dict[type[ResultLookupError], int] = {
    NoMatchingResultError: 2,
    AmbiguousResultError: 3,
    TestDidNotFailError: 4,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Show one failed test from Allure results.")
    parser.add_argument("--results-dir", type=Path, required=True)
    parser.add_argument("--test", required=True, help="node id, full name or test name")
    parser.add_argument("--text-limit", type=int, default=DEFAULT_TEXT_LIMIT)
    args = parser.parse_args(argv)
    results_dir: Path = args.results_dir
    try:
        path, result = find_failed_result(results_dir, args.test)
    except ResultLookupError as error:
        print(error, file=sys.stderr)
        return EXIT_CODES[type(error)]
    report = build_report(path, result, results_dir, text_limit=args.text_limit)
    print(report.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
