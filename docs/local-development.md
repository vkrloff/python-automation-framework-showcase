# Local development

## Setup

You need [uv](https://docs.astral.sh/uv/) and Docker with Compose. uv installs the right Python
version itself.

```bash
docker compose up -d --wait            # start Juice Shop on http://localhost:3000, wait until healthy
uv sync --all-groups                   # create .venv with all dependencies
uv run playwright install chromium     # once per Playwright version
uv run pre-commit install              # enable git hooks
uv run pytest                          # run all tests
docker compose down                    # stop Juice Shop
```

The defaults work without any configuration. To change the base URL or timeouts, copy
[`.env.example`](../.env.example) to `.env`.

## Running a part of the suite

```bash
uv run pytest -m unit                  # framework unit tests, no Juice Shop needed
uv run pytest -m api                   # API tests
uv run pytest -m ui                    # UI tests, headless
uv run pytest -m smoke                 # critical path
```

## Parallel runs and debugging

Tests run in parallel by default with [pytest-xdist](https://pytest-xdist.readthedocs.io/)
(`-n auto --dist worksteal`, one worker per CPU). Every test sets up its own data, so any order and
any worker split must pass. To debug in a single process, for example with `breakpoint()`,
`--headed` or `--playwright-debug`, pass `-n 0`:

```bash
uv run pytest -m ui -n 0 --headed
```

The reasoning and the measurements are in [ADR 0001](adr/0001-parallel-execution.md).

## UI tests

Each test gets a fresh browser context: the welcome banner and cookie consent are dismissed
through cookies, and tests that need a signed-in user get one through the API, not the login form.

For a failed test, a screenshot and a Playwright trace are attached to the Allure report and kept
in `test-results/`, in one folder per xdist worker (no worker folder with `-n 0`):

```bash
uv run playwright show-trace test-results/<worker>/<test>/trace.zip
```

## Allure report

**From a local run** (needs Java and the
[Allure 2 command line](https://allurereport.org/docs/v2/install/); CI uses Java 17):

```bash
uv run pytest --alluredir=allure-results --clean-alluredir
JUICE_SHOP_IMAGE=$(docker compose config --images) uv run python -m framework.reporting
allure serve allure-results            # generate the report and open it in a browser
```

**From a pull request** (no Java needed): download the report built by CI. Serve it over HTTP,
because it does not load from `file://`.

```bash
gh run download <run-id> --name allure-report --dir allure-report
python3 -m http.server --directory allure-report 8080    # then open http://localhost:8080
```

## Quality checks

```bash
uv run ruff check . && uv run ruff format --check .
uv run mypy                            # strict type check
uv run pre-commit run --all-files      # everything the git hooks run
```
