# Filing Jira bugs from CI failures

After you have triaged a failed CI test as a product bug, the
[`/file-jira-bug`](../.claude/skills/file-jira-bug/SKILL.md)
[Claude Code skill](https://code.claude.com/docs/en/skills) does the paperwork:

```text
/file-jira-bug https://github.com/<owner>/<repo>/actions/runs/<run-id> tests/api/test_products.py::test_search_returns_matching_products[apple]
```

The test can be a node id, `module#function` or a test name.

## What it does

1. Downloads the run's `allure-results-*` artifacts with `gh` and extracts that test's result
   with `python -m framework.reporting.find_failure` (error, Allure steps, curl and screenshot
   attachments, parameters, environment).
2. Searches Jira for open issues about the same test, by a `ci-test-<id>` label that stays the
   same across runs and parameter sets, and offers to comment on one instead.
3. Drafts the issue: summary, steps to reproduce from the Allure steps, expected and actual
   result, environment (Juice Shop image, commit, branch), links to the CI run and the Allure
   report, labels `ci-found`, `ci-test-<id>` and `api`/`ui`.
4. Shows the full draft and creates nothing until you confirm; then returns the issue link.

## What keeps a person in control

- It runs only when you type the command (`disable-model-invocation`); Claude never starts it on
  its own.
- Only read-only Jira and GitHub calls are pre-approved. Creating an issue or a comment also asks
  for permission.

## Setup

Once per user:

1. Jira access goes through the official
   [Atlassian Rovo MCP server](https://support.atlassian.com/atlassian-rovo-mcp-server/docs/getting-started-with-the-atlassian-remote-mcp-server/)
   with OAuth, declared in [`.mcp.json`](../.mcp.json). There is no Jira token anywhere. Run `/mcp`
   in Claude Code, approve the project server **atlassian** and sign in in the browser. It acts
   with your own Jira permissions; an org admin can revoke the access.
2. Name the Jira target in your `.env` (not secret, but per user; see
   [`.env.example`](../.env.example)):

   ```bash
   JIRA_SITE=your-site.atlassian.net
   JIRA_PROJECT_KEY=JSQA
   JIRA_ISSUE_TYPE=Bug        # optional, default Bug
   ```

3. `gh auth status` must show a login that can read the repository's Actions artifacts.

Artifacts expire after the repository's retention period (90 days by default); after that the
skill cannot read the run.
