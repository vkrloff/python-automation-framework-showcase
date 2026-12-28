# Juice Shop QA: test automation framework in Python

API, UI and load test automation for [OWASP Juice Shop](https://owasp-juice.shop), an online store,
with a typed framework, parallel runs and a full CI pipeline from pull request to published report.

[![CI](https://github.com/vkrloff/python-automation-framework-showcase/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/vkrloff/python-automation-framework-showcase/actions/workflows/ci.yml)
[![Allure report](https://img.shields.io/badge/test%20report-Allure-blue)](https://vkrloff.github.io/python-automation-framework-showcase/)
[![Python 3.13](https://img.shields.io/badge/python-3.13-blue)](.python-version)

**[Live test report](https://vkrloff.github.io/python-automation-framework-showcase/)**: results of
the latest run on `main`, with history.

**Stack:** Python 3.13, pytest, Playwright, requests, Pydantic v2, Allure, Docker Compose, GitHub
Actions, Locust, uv, ruff, mypy.

## What this project demonstrates

- **Layered framework:** [API clients](src/framework/api), [Pydantic v2 models](src/framework/models),
  [page objects](src/framework/ui/pages) and [components](src/framework/ui/components). Tests contain
  no raw HTTP calls or locators.
- **Strict typing:** `mypy --strict` covers the framework and the tests
  ([config](pyproject.toml)).
- **API-driven test data for UI tests:** the [checkout test](tests/ui/test_checkout.py) prepares its
  user, basket, address and card through the API, and [signs in](src/framework/ui/browser_state.py)
  without the login form.
- **Parallel runs and UI sharding:** pytest-xdist by default, optional CI shards behind one
  [gate job](.github/workflows/ci.yml), with [measurements](docs/adr/0001-parallel-execution.md)
  behind the defaults.
- **Allure reporting:** run history, [defect categories](src/framework/reporting/categories.json), and
  request logs with [masked secrets](src/framework/api/allure_attach.py).
- **CI quality gates:** lint, types, unit, API and UI checks are required to merge. Actions are
  [pinned by commit SHA](docs/ci.md#supply-chain-and-permissions).
- **Useful Slack alerts:** only a failed `main` and its fix are reported. The
  [policy](src/framework/notifications/policy.py) is plain Python with
  [unit tests](tests/unit/test_notifications.py).
- **Exploratory testing** with Playwright MCP: a [session report](docs/exploratory/2026-12-16-juice-shop-session.md)
  with findings and six scenarios, all automated since.
- **Load tests with a verdict:** [Locust users](load/users.py) reuse the API clients, and
  [limits per endpoint group](docs/load-testing.md) come from measured CI runs.
- **AI-assisted bug filing:** the [`/file-jira-bug`](.claude/skills/file-jira-bug/SKILL.md) Claude Code
  skill drafts a Jira issue from a failed CI test. A person triages first and confirms the draft.

## Architecture

Tests use page objects and API clients; both work with the same typed models.

```mermaid
flowchart TD
    tests["Tests<br/>tests/api, tests/ui"]
    ui["Page objects and components<br/>framework.ui"]
    api["API clients<br/>framework.api"]
    data["Test data factories<br/>framework.data"]
    models["Pydantic v2 models<br/>framework.models"]
    sut["OWASP Juice Shop<br/>Docker, pinned version"]

    tests --> ui
    tests --> data
    tests --> api
    ui --> models
    data --> models
    api --> models
    ui -->|"browser (Playwright)"| sut
    models -->|"JSON over HTTP (requests)"| sut
```

The CI pipeline ([details](docs/ci.md)):

```mermaid
flowchart TD
    lint["Lint<br/>ruff, mypy"]
    unit["Unit tests"]
    api["API tests"]
    shards["UI shards<br/>1 to N"]
    gate["UI tests<br/>gate job"]
    report["Allure report"]
    pages["GitHub Pages<br/>main only"]
    slack["Slack<br/>main: failed or fixed"]

    lint --> api
    lint --> shards
    unit --> api
    unit --> shards
    shards --> gate
    api --> report
    shards --> report
    report --> pages
    pages --> slack
    gate --> slack
```

The report is built from the shards and not from the gate, so a run with failed tests still gets one.

## Quick start

You need Docker and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/vkrloff/python-automation-framework-showcase.git
cd python-automation-framework-showcase
docker compose up -d --wait            # start Juice Shop on http://localhost:3000
uv sync --all-groups                   # install Python and dependencies
uv run playwright install chromium     # install the browser
uv run pytest                          # run all tests in parallel
docker compose down                    # stop Juice Shop
```

Debugging, running a part of the suite and building the report locally:
[Local development](docs/local-development.md).

## Project structure

```text
src/framework/
  api/             API clients
  models/          request and response models
  data/            test data factories
  ui/              page objects, components, browser session
  reporting/       Allure metadata, defect categories, failure lookup
  notifications/   Slack policy and message
  performance/     load profiles, limits and verdict
tests/
  unit/            tests of the framework itself
  api/             Juice Shop API tests
  ui/              Juice Shop UI tests
load/              Locust users, load shape and hooks
docs/              strategy, guides, decision records, exploratory report
.claude/skills/    the /file-jira-bug skill
```

## Test strategy

- **API tests** check the backend contract; **UI tests** check the main customer flows up to a placed
  order. **Unit tests** check the framework and CI tooling, not Juice Shop.
- **Load tests** run weekly and on demand, not on pull requests, because shared runners are too noisy to
  block a merge.
- Every test creates its own data and can run alone, in any order and in parallel.
- No automatic retries and no fixed delays: a flaky test is investigated, not hidden.
- Juice Shop is vulnerable on purpose, so its intended vulnerabilities are not reported as defects.

Full version, including test counts per level and known gaps: [Test strategy](docs/test-strategy.md).

## Key decisions

- [ADR 0001](docs/adr/0001-parallel-execution.md): run tests in parallel everywhere; keep UI sharding
  available but off, because measurements showed no gain at this size.
- [ADR 0002](docs/adr/0002-slack-notifications.md): notify Slack only about a failed or fixed `main`,
  through the official Slack action.
- [ADR 0003](docs/adr/0003-load-tests-do-not-gate-prs.md): run load tests on a schedule, not as a pull
  request check, with limits taken from CI runs.

## Reporting, notifications and bug triage

**Allure report** for `main`, with the trend across runs. The total includes the framework's unit
tests.

![Allure report overview: 147 passed tests, trend chart and environment details](docs/images/allure-overview.png)

**Slack message** with the commit and test totals, sent here in test mode
([setup](docs/slack-notifications.md)).

![Slack message from CI with workflow, branch, commit, author and test totals](docs/images/slack-notification.png)

**Jira issue** created by the `/file-jira-bug` skill, here from a test that fails on purpose
([how it works](docs/jira-bug-filing.md)).

<img src="docs/images/jira-bug.png" alt="Jira bug with steps to reproduce, expected and actual result, environment and evidence links" width="640">

## How this was built

I developed this project with [Claude Code](https://code.claude.com/docs/en/overview) as an AI pair.
I reviewed every plan before implementation and every diff before merge. The rules it works under are
in [CLAUDE.md](CLAUDE.md). An example of the process is the
[exploratory session report](docs/exploratory/2026-12-16-juice-shop-session.md), which led to the
current UI tests.

## Roadmap

- Security tests, starting with authorization between users
- Accessibility checks, based on the findings of the exploratory session

## License

[MIT](LICENSE)
