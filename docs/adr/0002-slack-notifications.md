# 0002. Notify Slack about a failed or fixed main with the official Slack action

- **Status:** Accepted
- **Date:** 2026-12-19

## Context

CI publishes an Allure report for every push to `main`, but nobody learns about a red `main`
unless they look. We want a Slack message without noise. Constraints:

- the message must not change the CI result, and must not fail runs that have no webhook (forks);
- the webhook URL is a secret (`SLACK_WEBHOOK_URL`) and must never reach the logs;
- commit messages are free text: quotes, newlines and `<>&` must not break the payload;
- the `main` ruleset blocks red pull requests, so a real failure on `main` is rare. The delivery
  path needs a way to be tested on demand.

## Decision

- **Policy:**
  - a push run on `main` notifies on failure, and on success only when the previous `main` run
    failed ("fixed");
  - pull requests and manual runs never notify;
  - the previous run is the completed push run on `main` with the highest run number below the
    current one. Run numbers decide, not completion order. A re-run compares with its own
    previous attempt.
- **Code:** the policy and the Block Kit message are Python, in `framework.notifications`. They
  are Pydantic models and pure functions, covered by unit tests. The workflow only gathers inputs
  (job results, recent runs, the Allure `widgets/summary.json`, git commit) and passes them
  through env.
- **Delivery:** `slackapi/slack-github-action` v4.1.0, pinned by SHA. It is used with
  `webhook-type: incoming-webhook`, `payload-file-path` (no templating) and `errors: true`.
  The notify job has `continue-on-error: true`.
- **Missing secret:** a `::notice::`, then the job skips sending.
- **Test mode:** the `slack_test` input of a manual run sends a `[TEST]` message whatever the
  result. It goes through the same secret check and the same action.

## Consequences

- A broken `main` is visible in Slack within a minute. A run of green builds stays silent.
- The notify job costs one short runner per push to `main` (checkout + cached `uv sync`).
- Third-party code (the Slack action) receives the webhook URL. This is mitigated by the
  publisher (Slack), the SHA pin and Dependabot updates. The URL can only post to one channel.
- A failed send shows as a failed `Slack notification` job, while the run's result stays the
  same.
- Revisit if we need threads or message updates: those need a bot token and `chat.postMessage`,
  which the same action supports.

## Alternatives considered

- **`curl` to the webhook:** no third-party code sees the secret, but retries, rate-limit
  handling and error reporting would have to be written by hand. The action does all three, so
  the action wins on maintenance.
- **Payload templated in YAML (`payload` with `${{ }}`):** shorter, but a commit message with
  quotes or newlines breaks parsing, and the policy could not be tested.
- **Notify on every main run:** noisy. People stop reading the channel.
