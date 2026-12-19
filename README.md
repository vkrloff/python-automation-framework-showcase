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

## Slack notifications

CI posts to Slack only when it matters:

- **failed**: every failed push run on `main`;
- **fixed**: the first green push run on `main` after a failed one (a re-run compares with its own
  previous attempt);
- never for pull requests, and never for a green run after a green run.

The message shows the status, workflow and run number, branch, short commit SHA with its subject,
author, and the test totals (passed / failed / broken / skipped) from the Allure report. It has
buttons to the CI run and the published report. The notify job never changes the result of a run.
The design and the choice of the official
[Slack GitHub Action](https://github.com/slackapi/slack-github-action) over plain `curl` are in
[ADR 0002](docs/adr/0002-slack-notifications.md).

**Setup** (once per repository):

1. Go to <https://api.slack.com/apps> → **Create New App** → **From scratch**, and pick the
   workspace.
2. Open **Incoming Webhooks**, switch it **On**, then **Add New Webhook to Workspace**. Pick the
   channel and copy the webhook URL.
3. Store the URL as the repository secret `SLACK_WEBHOOK_URL`. `gh` asks for the value, so it does
   not end up in your shell history:

   ```bash
   gh secret set SLACK_WEBHOOK_URL
   ```

   Or use **Settings → Secrets and variables → Actions → New repository secret**.

Without the secret (for example in a fork), the job skips sending with a notice instead of failing.

**Test mode.** A real notification needs a failed or fixed `main`, which the branch ruleset makes
rare. To check the setup end to end (secret, action, webhook) on any branch, start a manual run
with `slack_test`. It always sends a message prefixed with `[TEST]`, whatever the result:

```bash
gh workflow run ci.yml --ref <branch> -f slack_test=true
```

Or use **Actions → CI → Run workflow** and tick the Slack test box. Off `main` the message has no
report button, because only `main` publishes the report.

**Local preview.** The message is built by `python -m framework.notifications`. This command
builds a sample payload that you can paste into
[Block Kit Builder](https://app.slack.com/block-kit-builder):

```bash
GITHUB_SERVER_URL=https://github.com GITHUB_REPOSITORY=owner/repo GITHUB_WORKFLOW=CI \
GITHUB_RUN_ID=1 GITHUB_RUN_NUMBER=1 GITHUB_SHA=$(git rev-parse HEAD) GITHUB_REF_NAME=main \
NEEDS='{"api": {"result": "failure"}}' COMMIT_SUBJECT="$(git log -1 --format=%s)" \
uv run python -m framework.notifications --output slack-payload.json
```

## Filing Jira bugs from CI failures

After you have triaged a failed CI test as a product bug, the
[`/file-jira-bug`](.claude/skills/file-jira-bug/SKILL.md) [Claude Code skill](https://code.claude.com/docs/en/skills)
does the paperwork:

```text
/file-jira-bug https://github.com/<owner>/<repo>/actions/runs/<run-id> tests/api/test_products.py::test_search[apple]
```

The test can be a node id, `module#function` or a test name. The skill:

1. downloads the run's `allure-results-*` artifacts with `gh` and extracts that test's result
   with `python -m framework.reporting.find_failure` (error, Allure steps, curl and screenshot
   attachments, parameters, environment);
2. searches Jira for open issues about the same test, by a `ci-test-<id>` label that stays the
   same across runs and parameter sets, and offers to comment on one instead;
3. drafts the issue: summary, steps to reproduce from the Allure steps, expected and actual
   result, environment (Juice Shop image, commit, branch), links to the CI run and the Allure
   report, labels `ci-found`, `ci-test-<id>` and `api`/`ui`;
4. shows the full draft and creates nothing until you confirm; then returns the issue link.

It only runs when you type the command (`disable-model-invocation`); Claude never starts it on
its own. Only read-only calls are pre-approved: creating an issue or a comment also asks for
permission.

**Setup** (once):

1. Jira access goes through the official
   [Atlassian Rovo MCP server](https://support.atlassian.com/atlassian-rovo-mcp-server/docs/getting-started-with-the-atlassian-remote-mcp-server/)
   with OAuth, declared in [`.mcp.json`](.mcp.json). There is no Jira token anywhere. Run `/mcp`
   in Claude Code, approve the project server **atlassian** and sign in in the browser. It acts
   with your own Jira permissions; an org admin can revoke the access.
2. Name the Jira target in your `.env` (not secret, but per user; see `.env.example`):

   ```bash
   JIRA_SITE=your-site.atlassian.net
   JIRA_PROJECT_KEY=JSQA
   JIRA_ISSUE_TYPE=Bug        # optional, default Bug
   ```

3. `gh auth status` must show a login that can read the repository's Actions artifacts.

Artifacts expire after the repository's retention period (90 days by default); after that the
skill cannot read the run.

## Layout

```
src/framework/
  api/       typed API clients
  models/    Pydantic request/response models
  data/      test data factories
  notifications/ Slack notify policy and Block Kit message for CI
  reporting/ Allure metadata, defect categories, report totals, failure lookup
  ui/        Playwright page objects
tests/
  api/       API tests
  ui/        UI tests
load/        Locust scenarios
docs/adr/    architecture decision records
docs/exploratory/  exploratory testing session reports
.claude/skills/     Claude Code skills (/file-jira-bug)
```
