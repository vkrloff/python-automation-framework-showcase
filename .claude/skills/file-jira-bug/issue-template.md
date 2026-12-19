# Issue template

## Fields

- **Project / type:** `JIRA_PROJECT_KEY` / `JIRA_ISSUE_TYPE` (default `Bug`)
- **Summary** (max 120 characters): `[CI][<api|ui>] <what is wrong, in product terms>`, e.g.
  `[CI][api] Product search returns price 1.99 for Apple Juice (1000ml), price list says 2.49`.
  `api` or `ui` is the second segment of the node id (`tests/<api|ui>/...`).
- **Labels:** `ci-found`, `<fingerprint_label>`, `<api|ui>`
- **Attachments:** the `screenshot` attachment, if any (not the trace: link its artifact).

## Description (Markdown)

~~~markdown
## Summary
<One or two sentences: what fails, where, since which run.>

## Steps to reproduce
Precondition: Juice Shop `<JuiceShop.Image>` running (`docker compose up -d --wait`).

1. <Allure step, as an action>
   1. <nested step>
2. ...

<For API steps:>
```bash
<curl attachment text, secrets redacted>
```

Automated: `uv run pytest -n 0 "<nodeid>"` at commit `<short sha>`.

## Expected result
<From the assertion and the test name.>

## Actual result
<What happened; for UI what the screenshot shows.>

```text
<clipped assertion message>
```

## Test data
<Allure parameters as `name = value`, or "none".>

## Environment
- Juice Shop: `<JuiceShop.Image>`
- Commit: [<short sha>](https://github.com/<owner>/<repo>/commit/<sha>) on branch `<branch>`
- CI: [<workflow> #<run number>, attempt <n>](<run url>) (`<event>`), <started_at UTC>
- Python: <Python.Version>

## Evidence
- CI run: <run url>
- Allure report: <see below>
- Allure results: [<artifact name>](<artifact url>)
- Playwright trace (UI): [<playwright-traces-ui-N>](<artifact url>), open with
  `uv run playwright show-trace <trace.zip>`
- Screenshot: attached

## Test
- Node id: `<nodeid>`
- Allure status: `<failed|broken>`; fingerprint label: `<fingerprint_label>`
~~~

**Allure report link**, by run event:

- `push` to `main`: `https://<owner>.github.io/<repo>/` (only the
  latest `main` run is published; say so if this run is not the latest).
- `pull_request`: the `allure-report` artifact page.
- anything else (e.g. `workflow_dispatch`): "not generated for this run", and link the Allure
  results artifact instead.

Leave out a line whose value is unknown, rather than writing a placeholder. Do not put backticks
inside link text: Jira then keeps the code style and drops the link.

## Comment

For an existing issue, a short comment, not a new description:

```markdown
Seen again in [<workflow> #<run number>](<run url>) on `<branch>` at
[<short sha>](https://github.com/<owner>/<repo>/commit/<sha>), Juice Shop `<image>`.

<"Same error." or the clipped new error message>

Evidence: <Allure report / results artifact link>
```
