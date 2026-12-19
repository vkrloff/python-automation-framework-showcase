# juice-shop-qa

[![CI](https://github.com/vkrloff/python-automation-framework-showcase/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/vkrloff/python-automation-framework-showcase/actions/workflows/ci.yml)
[![Test report](https://img.shields.io/badge/test%20report-Allure-blue)](https://vkrloff.github.io/python-automation-framework-showcase/)

Test automation framework for [OWASP Juice Shop](https://owasp-juice.shop), built to show
production-grade QA automation practice in Python: layered framework, strictly typed code,
isolated tests, and CI-ready infrastructure.

> **Status:** work in progress. The repository skeleton is in place; tests come next.

## Stack

| Area | Tools |
|---|---|
| Language / packaging | Python 3.13, [uv](https://docs.astral.sh/uv/) |
| Test runner | pytest |
| UI | Playwright (Python) |
| API | requests + Pydantic v2 models |
| Load | Locust |
| Reporting | Allure |
| Infra / CI | Docker Compose, GitHub Actions |
| Quality gates | ruff, mypy (strict), pre-commit |

## Quick start

```bash
docker compose up -d --wait        # start Juice Shop on http://localhost:3000, wait until healthy
uv sync --all-groups               # create .venv with all dependencies
uv run pre-commit install          # enable git hooks
uv run pytest                      # run tests
docker compose down                # stop Juice Shop
```

## Parallel runs

Tests run in parallel by default with [pytest-xdist](https://pytest-xdist.readthedocs.io/)
(`-n auto --dist worksteal`, one worker per CPU). Every test sets up its own data, so any order and
any worker split must pass. To debug in a single process, for example with `breakpoint()`,
`--headed` or `--playwright-debug`, pass `-n 0`:

```bash
uv run pytest -m ui -n 0 --headed
```

In CI the UI tests can also be split across runners (shards). The shard count comes from the
`UI_SHARDS` repository variable (1 to 9, default 1), or from the `ui_shards` input of a manual run.
At the current suite size one shard is the fastest. The reasoning and the measurements are in
[ADR 0001](docs/adr/0001-parallel-execution.md).

## UI tests

UI tests use Playwright with Chromium. Install the browser once, then run them against the started
Juice Shop:

```bash
uv run playwright install chromium     # once per Playwright version
uv run pytest -m ui                    # headless
uv run pytest -m ui --headed           # watch the browser
```

Each test gets a fresh browser context: the welcome banner and cookie consent are dismissed
through cookies, and tests that need a signed-in user get one through the API, not the login form.
For a failed test, a screenshot and a Playwright trace are attached to the Allure report and kept
in `test-results/`, in one folder per xdist worker (no worker folder with `-n 0`):

```bash
uv run playwright show-trace test-results/<worker>/<test>/trace.zip
```

## Test report

The [latest report for `main`](https://vkrloff.github.io/python-automation-framework-showcase/) is published to GitHub Pages after every push, with the
trend of the last 20 runs. Failures are grouped into product defects, infrastructure problems and
test defects.

**Local run** (needs Java and the
[Allure 2 command line](https://allurereport.org/docs/v2/install/); CI uses Java 17):

```bash
uv run pytest --alluredir=allure-results --clean-alluredir
JUICE_SHOP_IMAGE=$(docker compose config --images) uv run python -m framework.reporting
allure serve allure-results        # generate the report and open it in a browser
```

**Pull request run** (no Java needed): download the report built by CI. Serve it over HTTP, because
it does not load from `file://`.

```bash
gh run download <run-id> --name allure-report --dir allure-report
python3 -m http.server --directory allure-report 8080    # then open http://localhost:8080
```

## Layout

```
src/framework/
  api/       typed API clients
  models/    Pydantic request/response models
  data/      test data factories
  reporting/ Allure metadata and defect categories
  ui/        Playwright page objects
tests/
  api/       API tests
  ui/        UI tests
load/        Locust scenarios
docs/adr/    architecture decision records
docs/exploratory/  exploratory testing session reports
```
