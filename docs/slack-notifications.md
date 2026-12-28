# Slack notifications

CI posts to Slack only when it matters:

- **failed**: every failed push run on `main`;
- **fixed**: the first green push run on `main` after a failed one (a re-run compares with its own
  previous attempt);
- never for pull requests, and never for a green run after a green run.

[Load tests](load-testing.md) post only when a scheduled run fails. That message shows the profile, users,
requests per second and the exceeded limits instead of test totals.

The message shows the status, workflow and run number, branch, short commit SHA with its subject,
author, and the test totals (passed / failed / broken / skipped) from the Allure report. It has
buttons to the CI run and the published report. The notify job never changes the result of a run.

The policy and the message are Python code with unit tests, in
[`framework/notifications`](../src/framework/notifications). The design and the choice of the official
[Slack GitHub Action](https://github.com/slackapi/slack-github-action) over plain `curl` are in
[ADR 0002](adr/0002-slack-notifications.md).

## Setup

Once per repository:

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

## Test mode

A real notification needs a failed or fixed `main`, which the branch ruleset makes rare. To check the
setup end to end (secret, action, webhook) on any branch, start a manual run with `slack_test`. It
always sends a message prefixed with `[TEST]`, whatever the result:

```bash
gh workflow run ci.yml --ref <branch> -f slack_test=true
```

Or use **Actions → CI → Run workflow** and tick the Slack test box. A manual run has no report
button, because only a push to `main` publishes the report.

The load test workflow has the same option:
`gh workflow run load.yml -f profile=smoke -f slack_test=true`.

## Local preview

The message is built by `python -m framework.notifications`. This command builds a sample payload
that you can paste into [Block Kit Builder](https://app.slack.com/block-kit-builder):

```bash
GITHUB_SERVER_URL=https://github.com GITHUB_REPOSITORY=owner/repo GITHUB_WORKFLOW=CI \
GITHUB_RUN_ID=1 GITHUB_RUN_NUMBER=1 GITHUB_SHA=$(git rev-parse HEAD) GITHUB_REF_NAME=main \
NEEDS='{"api": {"result": "failure"}}' COMMIT_SUBJECT="$(git log -1 --format=%s)" \
uv run python -m framework.notifications --output slack-payload.json
```
