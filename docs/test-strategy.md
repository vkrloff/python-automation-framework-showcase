# Test strategy

How [OWASP Juice Shop](https://owasp-juice.shop), the system under test (SUT), is tested in this
repository, and why.

## Scope

**In scope:** the customer's main path through the shop: registration, login, catalogue and search,
product details, reviews, basket, checkout and order confirmation. It is tested through the REST API
and through the web UI. The same path is also load tested.

**Out of scope:**

- **Intended vulnerabilities.** Juice Shop is insecure on purpose. Its built-in challenges are not
  reported as defects, and test data avoids triggering them (for example, no SQL characters in
  search terms).
- **Browsers other than Chromium**, and mobile layouts.
- **Admin features, the deluxe membership and the chatbot.**
- **Security and accessibility testing.** These are on the [roadmap](../README.md#roadmap).

## Test levels

| Level | Tests | What is under test | Needs Juice Shop | Marker |
|---|---:|---|---|---|
| Unit | 181 | **The framework and CI tooling, not Juice Shop** | no | `unit` |
| API | 10 | Juice Shop REST API | yes | `api` |
| UI | 19 | Juice Shop in the browser | yes | `ui` |
| Load | 3 profiles | Juice Shop under concurrent users (Locust) | yes | n/a |

Counts as of 2026-12-28, with each parametrized case counted once. **Juice Shop itself is covered by
29 tests (10 API + 19 UI).** The total in the Allure report also includes the 181 unit
tests. Load tests are not part of it.

### Unit: is the tooling correct?

A wrong notification rule or a broken data factory would make the other results misleading, so the
tooling has its own tests. They take milliseconds and never contact Juice Shop. They cover:

- the Slack notification policy (failed, fixed, stay quiet) and the message it builds;
- Allure metadata, the defect category rules, and the lookup of a failed test for the Jira skill;
- data factories: unique values, values within the form limits, choice of a product in stock;
- API client requests: endpoint names, URLs, headers, and what is reported to Allure;
- load test profiles, limits, verdict and summary;
- small helpers: URL joining, price formatting, card number masking, the browser session script;
- parsing of API models with unusual shapes.

### API: does the backend keep its contract?

Registration, login (valid and wrong password), the authenticated session, the product list, search,
removing a basket item, and checkout up to a trackable order. Every successful response is parsed into a Pydantic model, so a missing or mistyped field
fails the test.

### UI: do the user flows work?

- Login, registration with client-side validation, and the duplicate email error
- Search with and without results, product details, product reviews
- Basket for a signed-in user, and a guest basket that is kept after login
- Checkout from a filled basket to the order confirmation

UI tests drive only the steps they are about. Where the backend state matters, they also check the
result through the API: the checkout test reads the placed order back, for example.

The `smoke` marker selects the critical path across API and UI: `uv run pytest -m smoke`.

### Load: does it hold up under concurrent users?

Three kinds of virtual customers browse, fill a basket and order through the same API clients. Limits
apply per endpoint group: p95 response time and share of failed requests. They run weekly and on demand
and do not block pull requests ([ADR 0003](adr/0003-load-tests-do-not-gate-prs.md)). Profiles, think
times and limits are in [Load testing](load-testing.md).

### Choosing what to automate

UI scenarios come from [exploratory sessions](exploratory/2026-12-16-juice-shop-session.md). Each
session report lists candidates with their value and flakiness risks, and also what is *not* worth
automating in the UI.

## Test data

- **Each test creates its own state through the API.** A fresh user is registered per test; baskets,
  addresses and cards are added by API clients. Signed-in UI tests receive their session through the
  API instead of the login form.
- **Factories** in [`framework/data`](../src/framework/data) build typed data. Values that must not
  clash, such as emails and review texts, contain a UUID.
- **No shared mutable state** between tests, and no required order.
- **Data that is shared by nature is handled explicitly.** Product stock is checked before an order,
  and the best-stocked product is used. Reviews pile up, so a test finds its own by unique text and
  never asserts the count.
- **Expected values come from the API**, not from hardcoded prices or names.

## Environments

- Juice Shop runs in Docker, pinned to a release in [`docker-compose.yml`](../docker-compose.yml).
  Results do not change because `latest` moved.
- Tests start only after the container's healthcheck passes (`docker compose up -d --wait`).
- In CI the API job and every UI shard start their own container, so they share no data.
- The base URL and timeouts come from environment variables or `.env`
  ([`config.py`](../src/framework/config.py)). No host is hardcoded in tests.

## Parallelism

Every `pytest` run uses one pytest-xdist worker per CPU, locally and in CI. This is mostly a check on
test independence: at the current size it saves little time. In CI, UI tests can also be split across
runners; the default is one shard, because measurements showed no gain from more. The numbers are in
[ADR 0001](adr/0001-parallel-execution.md).

## Flakiness policy

- **No automatic retries.** A retry that passes hides a problem, so none are configured.
- **No fixed delays.** Tests use Playwright's auto-waiting and web-first assertions, or wait for a
  specific response.
- **A failed precondition is not a product failure.** When the data a test needs is missing, it
  raises `PreconditionError`, and the report shows the test as broken rather than failed.
- **Find the cause first.** When a test is flaky, decide whether the reason is test isolation, the
  locator or the SUT under load before changing how it runs.
- **Evidence is kept.** A failed UI test has a screenshot and a Playwright trace in the report.

## Reporting and defect triage

1. **Allure** groups failures into [categories](../src/framework/reporting/categories.json): product
   defects, API contract defects, UI expectation timeouts, infrastructure problems and test defects.
   The category is a starting point, not a verdict.
2. **Slack** reports a failed `main`, and the first green run after it
   ([details](slack-notifications.md)).
3. **A person triages the failure** using the report, the screenshot and the trace: product bug, test
   bug or environment.
4. **Jira.** For a product bug, the [`/file-jira-bug` skill](jira-bug-filing.md) collects the
   evidence, looks for duplicates and drafts the issue. Nothing is created until a person confirms.

## CI quality gates

A pull request can be merged into `main` only when these checks pass:

| Check | What it runs |
|---|---|
| Lint | ruff check, ruff format, mypy in strict mode |
| Unit tests | `pytest -m unit` |
| API tests | `pytest -m api` against a fresh container |
| UI tests | Gate job: passes only if every UI shard passed |

API and UI tests start only after lint and unit tests pass. Details are in
[CI pipeline](ci.md).

## Known gaps

- API coverage is narrow. Basket and checkout have only their main path covered, and reviews,
  addresses and cards are used for setup and cross-checks but have no API tests of their own.
- There are no authorization tests, such as one user trying to read another user's basket.
- UI tests run in one browser engine.
- Load limits catch only large slowdowns. Two of them rest on a single outlier run, and the capacity of
  the shop is unknown: `stress` found no saturation up to 200 users.
