# CLAUDE.md

## Project

Portfolio test automation framework for **OWASP Juice Shop**, meant to show Middle/Senior QA
Automation skills in Python. Quality of the framework (design, typing, reliability) matters more
than test count.

- **SUT:** `bkimminich/juice-shop` (pinned tag in `docker-compose.yml`), `http://localhost:3000`.
  It is a deliberately vulnerable app: some "bugs" are intended challenges. Do not report them as defects.
- **Stack:** Python 3.13 + uv, pytest, Playwright (Python), requests, Pydantic v2,
  pydantic-settings, Locust, Allure, Docker Compose, GitHub Actions.

## Structure

```
src/framework/          installable package `framework` (src layout)
  api/                  API clients; return Pydantic models. A transport sends the requests and
                        reports them (Allure by default). Ids go in `path_params`, not the path
  models/               Pydantic v2 models for every request/response payload
  data/                 test data factories (unique, randomized, typed)
  notifications/        Slack notify policy and Block Kit message for CI
  performance/          load profiles, limits, verdict (never imports Locust)
  reporting/            Allure metadata (environment, executor, defect categories), report totals
  ui/                   Playwright UI layer
    pages/              page objects, one per SPA route
    components/         navbar, product card, dialogs
    browser_state.py    dismissed popups and API-based sign-in for a browser context
tests/
  conftest.py           shared fixtures (config, API clients, auth)
  unit/                 framework unit tests, no SUT (marker: unit)
  api/                  API tests (marker: api)
  ui/                   UI tests (marker: ui)
load/                   Locust users, shape, hooks (dependency group `load`); the only place that
                        may import `locust`, because the import patches the process with gevent
docs/                   test strategy, design notes
  adr/                  architecture decision records (copy 0000-template.md)
  exploratory/          exploratory testing session reports
```

Layering: `tests -> framework.ui / framework.api -> framework.models`. Tests never use raw
`requests` calls or raw locators; they go through clients and page objects.

## Commands

```bash
docker compose up -d --wait            # start SUT, block until healthcheck passes
docker compose down                    # stop SUT
uv sync --all-groups                   # install everything (dev + load groups)
uv run pytest                          # all tests, in parallel (xdist `-n auto` in addopts)
uv run pytest -n 0                     # single process, for debugging
uv run pytest -m unit                  # framework unit tests (no SUT needed)
uv run pytest -m api                   # API tests only
uv run pytest -m ui                    # UI tests only
uv run locust -f load/locustfile.py --headless --load-profile smoke   # see docs/load-testing.md
uv run ruff check . && uv run ruff format --check .
uv run mypy                            # strict type check (src, tests, load)
uv run pre-commit run --all-files      # every quality gate
```

Do not run `playwright install` unless asked.

## Coding rules

1. **Strict typing.** `mypy --strict` must pass. Annotate everything; no bare `Any` or
   `# type: ignore` without a code and a reason comment. Every API payload and response is a
   Pydantic v2 model. Never pass raw dicts around.
2. **No sleeps.** `time.sleep`, `page.wait_for_timeout` and fixed delays are forbidden. Use
   Playwright auto-waiting and web-first assertions (`expect(...)`). For async backend state, use
   a polling helper with an explicit timeout and condition.
3. **Independent tests.** Each test sets up its own state, can run alone, in any order and in
   parallel (pytest-xdist). No shared mutable state between tests and no test ordering.
4. **Test data only via factories / API.** Build data with factories in `framework/data` and set
   up state through the API (e.g. register a fresh user per test), never through the UI or
   hardcoded shared accounts. Seeded Juice Shop accounts are used only where a test is about them,
   and are named in one constants module.
5. **Config from the environment.** Base URL and credentials come from settings
   (`pydantic-settings`, `.env`). No hardcoded hosts in code.
6. **Assertions** live in tests (or dedicated assertion helpers), not in page objects or clients.
   Clients return data; tests decide what is correct.
7. **Style.** ruff (lint + format, line length 100) decides formatting. Keep functions small and
   names descriptive; use markers `unit` / `api` / `ui` / `smoke` (strict markers are enabled).
8. **Before you finish** a change, run ruff, mypy and pytest and make sure they pass.
