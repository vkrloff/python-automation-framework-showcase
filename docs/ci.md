# CI pipeline

The main GitHub Actions workflow, [`ci.yml`](../.github/workflows/ci.yml), runs on every pull request, on
every push to `main`, and on demand. Load tests have [their own](#load-tests). The
[README](../README.md#architecture) has a diagram.

## Jobs

| Job | Runs after | What it does |
|---|---|---|
| Lint | | ruff check, ruff format, mypy strict |
| Unit tests | | Framework tests, no Juice Shop |
| Plan UI shards | | Turns the shard count into a job matrix |
| API tests | Lint, Unit | Starts Juice Shop, runs `pytest -m api` |
| UI shard i/N | Lint, Unit, Plan | Starts Juice Shop, runs its part of `pytest -m ui` |
| UI tests | UI shards | Gate: fails unless the plan and every shard succeeded |
| Allure report | Unit, API, UI shards | Merges all results into one report |
| Deploy report | Allure report | Publishes to GitHub Pages (`main` only) |
| Slack notification | All of the above | See [Slack notifications](slack-notifications.md) |

**Required checks** on `main`: Lint, Unit tests, API tests, UI tests.

The gate job exists because a matrix reports one check per shard, so the names change with the shard
count. It gives the branch ruleset one stable name. The report depends on the shards and not on the
gate, so a run with failed tests still gets a report.

## UI shards

The shard count (1 to 9, default 1) comes from the `ui_shards` input of a manual run, else from the
`UI_SHARDS` repository variable. To compare counts on one commit:

```bash
gh workflow run ci.yml --ref <branch> -f ui_shards=2
```

At the current suite size one shard is the fastest, because a shard's setup takes longer than its
tests. The measurements, and the signal for raising the count, are in
[ADR 0001](adr/0001-parallel-execution.md).

## Report on GitHub Pages

The [latest report for `main`](https://vkrloff.github.io/python-automation-framework-showcase/) is
published after every push, with the trend of the last 20 runs. A deployment replaces the whole site,
so the workflow first downloads the history from the published report and passes it to the new one.

Pull requests do not publish. Their report is a run artifact named `allure-report`
([how to open it](local-development.md#allure-report)).

**Setup** (once per repository): **Settings → Pages → Source: GitHub Actions**.

## Load tests

[`load.yml`](../.github/workflows/load.yml) runs every Monday at 03:17 UTC with the `load` profile, and
on demand with any profile. It never runs on pull requests and is not a required check
([ADR 0003](adr/0003-load-tests-do-not-gate-prs.md)). The verdict is in the job summary, the full report
in the `load-report` artifact. See [Load testing](load-testing.md).

## Supply chain and permissions

- Every action is pinned to a full commit SHA, and [Dependabot](../.github/dependabot.yml) proposes
  updates weekly. The Allure download is checked against a SHA-256 checksum.
- `uv.lock` is enforced (`UV_LOCKED`): an outdated lock file fails the run.
- In both workflows the token is read-only by default. Only the deploy job can write to Pages, and it
  runs no other third-party code.
- The Slack webhook URL is visible only to the two steps that need it.

## When a job fails

- Failed UI tests upload their Playwright traces as `playwright-traces-ui-<shard>`.
- The API and UI jobs print the Juice Shop logs.
- Raw results of every test job are kept as `allure-results-*` artifacts. The
  [`/file-jira-bug` skill](jira-bug-filing.md) reads these.
