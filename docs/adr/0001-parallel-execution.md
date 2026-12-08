# 0001. Run tests in parallel with pytest-xdist; keep UI sharding configurable, default off

- **Status:** Accepted
- **Date:** 2026-12-08

## Context

Tests ran serially in one process, and CI had a single `UI tests` job. We want the framework to be
parallel-safe by default, with a way to spread browser tests across CI runners as the suite grows,
without losing a single Allure report and without hiding flaky tests.

Size today: 45 tests (32 unit, 8 API, 5 UI) against one Juice Shop container.

**Baseline**, the last run on `main` before this change
([run 48078227565](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/48078227565),
commit 618eee4):

| Job | Wall clock | Of which tests | Main fixed costs |
|---|---:|---:|---|
| Lint | 15 s | n/a | uv sync, mypy |
| Unit tests | 12 s | 2 s | uv sync |
| API tests | 30 s | 1 s | Juice Shop start 19 s |
| **UI tests** | **73 s** | **6 s** | Chromium install 24 s (cache miss), Juice Shop start 23 s, uv 6 s |
| Allure report | 14 s | n/a | report generation 5 s |
| Deploy report | 13 s | n/a | Pages deploy 9 s |
| **Whole workflow** | **131 s** | | critical path: Lint → UI → report → deploy |

The UI job spends about 8 % of its time running tests. Its cost is per-runner setup.

## Decision

### 1. pytest-xdist everywhere: `-n auto --dist worksteal` in `addopts`

Every `pytest` run, local or CI, uses one worker per CPU. `-n 0` runs a single process for
debugging (`breakpoint()`, `--headed`, `--playwright-debug`).

**Why `worksteal`:** our durations are very uneven (a browser test takes about 1 s, a unit test about
1 ms). `worksteal` first splits tests evenly, then lets an idle worker take queued tests from a busy
one, which is what uneven suites need. `load` sends tests in batches and is fine but no better here.
`loadscope`/`loadfile` keep a module or class on one worker to reuse expensive fixtures, and we have
none: the only session fixtures are per-worker anyway (see below). `loadgroup` would serialise
marked tests, and our tests are independent by design, so nothing needs it.

CI runners (`ubuntu-24.04`, 4 vCPU) get 4 workers from `auto`. No fixed number is needed.

### 2. Fixtures and plugins made xdist-safe

A session-scoped fixture runs **once per worker**, not once per run. Every one in the run:

| Fixture | Defined in | What each worker gets | Safe |
|---|---|---|---|
| `settings` | tests/conftest.py | its own frozen `Settings` read from env/.env | yes |
| `base_url` | tests/ui/conftest.py | a string from `settings` | yes |
| `playwright`, `browser_type`, `launch_browser`, `browser` | pytest-playwright | its own driver and Chromium process | yes |
| `browser_type_launch_args`, `browser_context_args`, `connect_options`, `device`, `browser_name`, `browser_channel`, `is_chromium`/`is_firefox`/`is_webkit` | pytest-playwright | plain values | yes |
| `_pw_artifacts_folder` | pytest-playwright | its own temporary folder | yes |
| `delete_output_dir` (autouse) | pytest-playwright | deletes `--output` (`test-results/`) before its first test | **fixed** |
| `tmp_path_factory`, `tmpdir_factory` | pytest | per-worker base temp folder (xdist sets it) | yes |
| `pytestconfig`, `record_testsuite_property`, `doctest_namespace` | pytest | per-worker objects, unused by our tests | yes |

All other fixtures (API clients, `registered_user`, `context`, `page`, `authenticated_page`) are
function-scoped, and `UserFactory` makes UUID-based emails, so tests share no server-side data.

Three problems were found and fixed:

1. **Controller crash on a failed UI test (reproduced).** `tests/ui/conftest.py` attached
   screenshots and traces in `pytest_runtest_logreport`. Under xdist the controller calls that hook
   again for every report a worker sends. There, no Allure test is open, so `allure.attach` raised
   `KeyError: None` and the whole run ended in `INTERNALERROR`. The hook is now a
   `pytest_runtest_makereport` wrapper, which runs only where the test ran.
2. **`delete_output_dir` race.** A worker that starts its first test late (for example after it
   stole the test) would delete screenshots and traces that other workers had already kept. Each
   worker now writes to `test-results/<worker id>/`, so it deletes only its own folder.
3. **`--clean-alluredir` per worker.** allure-pytest cleans the results folder in every process's
   `pytest_configure`. The controller does it before starting the workers; a worker doing it again
   (for example a restarted one) would delete results already written. Workers now skip it.

Fixes 2 and 3 are in `pytest_configure` in tests/conftest.py and apply to workers only.

**Allure:** each worker writes its own UUID-named result files into the same folder, so no merge is
needed. In the report's Timeline, workers (and CI shards) appear as separate lanes.

### 3. UI sharding in CI: matrix + gate + merged report, default 1 shard

```
ui-plan ──┐
lint ─────┼─► ui-shards (matrix, fail-fast: false) ─┬─► UI tests (gate, required check)
unit ─────┘                                         └─► Allure report (+ unit, API) ─► deploy
```

- **`ui-plan`** turns the shard count into a matrix list. The count comes from the
  `workflow_dispatch` input `ui_shards`, else the repository variable `UI_SHARDS`, else **1**. It
  must be a number from 1 to 9. The job has no dependencies, so it runs alongside lint and unit.
- **`ui-shards`** (`UI shard i/N`) runs `pytest -m ui --splits N --group i`. `fail-fast: false`
  keeps one failing shard from cancelling the others.
- **`UI tests`** is a gate job with the exact name the ruleset requires. It runs with
  `if: always()` and fails unless the plan and every shard succeeded. That includes skipped shards,
  because GitHub counts a skipped required job as passed.
- **Allure report** downloads `allure-results-*` with `merge-multiple` (unit, API, every shard)
  into one folder and logs the number of merged results. Every test job uploads with
  `if-no-files-found: error`, so a shard that wrote nothing cannot pass for a complete report.

**Splitting: pytest-split, by test count for now.** pytest-split splits by recorded durations
from a committed `.test_durations` file. Without the file it splits evenly by count, and the
groups are deterministic, disjoint and cover the whole `-m ui` selection (verified). Simple
splitting (a hash or modulo plugin such as pytest-shard, or our own `collection_modifyitems`) would
do the same today. pytest-split costs nothing extra and makes duration balancing a one-command
change later:

```bash
uv run pytest -m ui -n 0 --store-durations   # writes .test_durations; commit it
```

Add the durations file when shard times in CI differ by more than a few seconds. With 5 tests of
about 1 s each there is nothing to balance yet.

## Measurements

### Local (12 CPUs, WSL2, Juice Shop in Docker; wall clock, median of 3)

| Suite | Serial | `-n 4` | `-n auto` (12) |
|---|---:|---:|---:|
| Unit (32) | 0.47 s | 1.13 s | 1.38 s |
| API (8) | 0.80 s | 1.45 s | 1.68 s |
| UI (5) | 4.90 s | 4.68 s | 4.98 s |
| All (45) | 5.21 s | 4.55 s | 4.62 s |

UI tests by worker count (time reported by pytest): `-n 1` 4.9 s, `-n 2` 3.9 s, `-n 5` 4.1 s.

What the numbers say:

- **Starting workers costs about 1 s.** That cost outweighs the parallel gain for the millisecond-
  scale unit and API suites. The full suite gains about 0.6 s.
- **UI tests stop scaling at 2 workers.** With one worker the five test bodies take 0.5 to 0.8 s
  each. With five workers they take 1.0 to 2.4 s each. Some of that is a cold browser in every
  worker, but even the cold first test of a serial run takes only 0.84 s. The rest is the system
  under test: Juice Shop is a single Node.js process, and during the 5-worker run it peaked at
  about 125 % CPU (`docker stats`) while serving the SPA to all browsers at once. Parallel UI
  throughput is capped by the one SUT container, not by the test runner.

**Flakiness:** none. The full suite passed 10 of 10 times with `-n auto` and 5 of 5 times with
`-n 24` (twice as many workers as CPUs, to stress Juice Shop), and every run wrote all 45 Allure
results. No retries or serial fallbacks were added. If a test becomes flaky under xdist, find out
whether the cause is test isolation or SUT concurrency before changing how it runs.

### CI (GitHub-hosted `ubuntu-24.04`, 4 vCPU)

Commit d20e0f7: the PR run plus four manual runs, one at a time, with `ui_shards` = 1, 2, 1, 2.
"UI wall" runs from the first UI job's start until `UI tests` finishes. "To report" runs from
workflow start until the Allure report finishes. Manual runs do not deploy, so this is the
comparable end point.

| Run | Shards | UI wall | UI runner time | Chromium apt step per shard | pytest UI time per shard | To report |
|---|---:|---:|---:|---|---|---:|
| [baseline](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/48078227565) (main, serial) | 1 job | 73 s | 73 s | 24 s ¹ | 4.7 s | 113 s |
| [PR](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/48095596062) | 1 | 128 s | 125 s | 82 s | 6.0 s | 211 s |
| [manual](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/48095764814) | 1 | 62 s | 58 s | 12 s | 4.3 s | 272 s ² |
| [manual](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/48098487464) | 1 | 64 s | 61 s | 14 s | 6.3 s | 109 s |
| [manual](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/48096702256) | 2 | 470 s | 524 s | 18 s / 409 s | 3.3 s / 5.8 s | 510 s |
| [manual](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/48098904002) | 2 | 491 s | 965 s | 437 s / 439 s | 6.2 s / 5.7 s | 534 s |

¹ Browser-cache miss: the whole Chromium download plus system packages. On a cache hit only the
system packages (`playwright install-deps`, i.e. apt) are installed.
² The Allure report's artifact download finished in 6 s, then the action idled about 3 minutes
before it exited. This happened once in 7 report jobs; the others took 15 to 19 s.

What the CI numbers say:

- **xdist does not speed up tests in CI either.** The UI tests take 4.3 to 6.3 s in pytest with
  4 workers, against 4.7 s serially. Unit and API take 0.5 to 1.2 s, against 0.1 to 0.3 s, which
  is worker start-up. Both are noise next to job setup.
- **A second shard does not shorten the tests.** A shard with 2 or 3 UI tests still takes
  3.3 to 6.2 s: each shard pays for worker and browser start-up and its own Juice Shop.
- **Setup decides the wall clock.** Leaving out the apt step, a UI shard job takes 39 to 54 s, of
  which the tests are about 5 s. A second shard roughly doubles UI runner time for no gain.
- **The apt step is the biggest variable, and sharding multiplies the exposure.** Across nine
  shard jobs (including a gate check with a forced failure), the cache-hit apt step took 12, 14,
  18, 65, 82, 409, 437, 439 and 439 s. In the slow ones the Ubuntu mirror timed out and fell to
  about 50 kB/s. The UI wall clock is the slowest shard, so every extra shard is one more chance
  to hit this. All four slow cases came from 2-shard runs, but nine samples clustered in time
  cannot show that sharding causes them. The step was already there before this change (PR #4).
- **The gate works.** With a forced failure in one of two shards, the other shard still finished,
  `UI tests` failed, and the report merged all 46 results (32 unit, 8 API, 6 UI).

Conclusion: **sharding does not pay off at this size.** The default stays at 1 shard.

## Consequences

- Parallel runs are the default, so every run checks that tests are independent.
- Unit and API runs are about 1 s slower locally (worker start-up). We accept that so there is one
  default everywhere.
- Debugging needs `-n 0`. Trace paths gain a worker folder:
  `test-results/gw0/<test>/trace.zip`.
- CI has two more jobs (`Plan UI shards` and the `UI tests` gate, about 5 s each, off the critical
  path of the report).
- **Sharding is in place but off (1 shard)** because at our size it does not pay off. Raise
  `UI_SHARDS` (Settings → Variables) when the "Run UI tests" step takes clearly longer than one
  shard's setup (about 40 to 55 s without the apt step), and compare with a manual run first
  (`gh workflow run ci.yml -f ui_shards=2`). Before adding shards, consider one Juice Shop
  container per worker, because the SUT, not the runner, limits UI parallelism.
- **Follow-up (separate change):** take apt off the UI job's critical path. Options are running
  the job in Playwright's container image pinned to our Playwright version, or caching the
  system packages. This matters more than sharding for UI wall-clock time today, and it has to be
  done before sharding can pay off.
- Watch the Allure report's artifact download. If the idle hang after download repeats, look at
  the action's issues and consider a step timeout.

## Alternatives considered

- **Serial runs (no xdist), or xdist only for some suites.** No faster today, but rejected:
  parallel runs on every commit keep proving that tests are independent, and they cost less than a
  second. One default everywhere is simpler than per-suite exceptions.
- **Fixed worker count in CI (`-n 4`).** Same as `auto` on current runners, and it would go stale
  if the runner size changed.
- **Duration-based splitting now** (pytest-split with `.test_durations`). Nothing to balance with 5
  similar tests, and the file needs refreshing. Postponed, not rejected.
- **Hard-coded `matrix: shard: [1, 2]`.** Simpler, but changing it needs a code change, and the
  shard count could not be compared on one commit. A plan job costs about 5 s, in parallel with
  lint.
- **Report job waiting for the gate.** Rejected: the gate also fails when the shards never ran, and
  then the report would start without UI results.
