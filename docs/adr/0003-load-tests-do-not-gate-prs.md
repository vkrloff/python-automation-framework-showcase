# 0003. Run load tests on a schedule, not as a pull request check

- **Status:** Accepted
- **Date:** 2026-12-28

## Context

We want to know when Juice Shop, or the way we test it, becomes slow or unreliable under concurrent
users. The load tests use Locust and the framework's own API clients. The question is where they
belong in CI.

- **The numbers depend on the runner.** GitHub-hosted runners are shared machines. Locust and Juice
  Shop also run on the same one.
- **A useful run takes time.** The `load` profile takes 6 minutes and `stress` takes 10, while the
  slowest required check takes about one minute.
- **A pull request rarely changes the result.** Juice Shop is a pinned image. Pull requests here
  change the test framework, not the shop.

### Baseline

Three runs of each profile on `ubuntu-24.04`, each on its own runner with a fresh database, on
2026-12-28. Runs: smoke [1](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/52313916781), [2](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/52313916438), [3](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/52313931441); load [1](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/52315941001), [2](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/52315940406), [3](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/52315941583); stress [1](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/52313908240), [2](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/52313908563), [3](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/52313908544).

p95 in ms, runs 1 / 2 / 3:

| Group | `smoke`, 20 users | `load`, 40 users | `stress`, 40 to 200 users |
|---|---:|---:|---:|
| catalog | 43 / 42 / 46 | 14 / 15 / 24 | 67 / 31 / 29 |
| auth | 80 / 56 / 83 | 30 / 19 / 17 | 110 / 79 / 62 |
| basket | 20 / 23 / 20 | 16 / 17 / **190** | 110 / 37 / 35 |
| checkout-data | 40 / 35 / 34 | 19 / 15 / 20 | 83 / 41 / 37 |
| order | 98 / 91 / 120 | 38 / 35 / **200** | 190 / 82 / 59 |
| Requests per second | 5.5 / 5.4 / 5.6 | 9.6 / 9.6 / 9.6 | see below |
| Failed requests | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 1 / 0 |

What the numbers say:

- **Identical runs differ a lot.** One `stress` runner had a p95 about 2.5 times that of the other
  two at 200 users, with the same throughput.
- **One `load` run is an outlier.** In run 3 the median times were normal, but some basket changes
  and checkouts took more than a second, starting about two minutes in. These requests write to the
  database. Slow disk access on that runner would explain it, but **that is a hypothesis, not a
  proven cause**: disk activity was not measured.
- **One request in about 56,000 failed under `stress`:** the server closed the connection without an
  answer. Juice Shop closes idle connections after 5 seconds, and users pause for about that long, so
  a request may meet a connection that is just closing. This is not proven either.

**`stress` did not reach saturation.** Throughput grew in step with the users up to the last stage,
200 users at this think time:

| Users | Requests per second | p95, ms | Juice Shop CPU, average, % of one core |
|---:|---:|---:|---:|
| 40 | 10.4 / 10.2 / 10.4 | 39 / 34 / 22 | 23 / 16 / 14 |
| 80 | 20.9 / 20.9 / 20.9 | 40 / 23 / 21 | 38 / 25 / 23 |
| 120 | 31.0 / 31.0 / 30.9 | 54 / 24 / 26 | 57 / 35 / 35 |
| 160 | 41.1 / 41.3 / 41.5 | 73 / 34 / 31 | 71 / 49 / 48 |
| 200 | 51.3 / 51.7 / 51.6 | 100 / 41 / 39 | 85 / 60 / 58 |

Locust used at most 10 % of a core, so it did not limit the results.

## Decision

- **Load tests do not run on pull requests and are not a required check.** They run weekly on `main`
  (Monday 03:17 UTC, `load` profile) and on demand, in [`load.yml`](../../.github/workflows/load.yml).
- **They still fail.** Exceeding a limit gives a non-zero exit code and a red run. A failed scheduled
  run posts to Slack.
- **The load level is 40 users. It was not derived from `stress`,** because `stress` found no
  saturation point to derive it from. It is the starting value from the plan, kept as a deliberate
  choice, and says nothing about the capacity of the shop.
- **Limits come from CI runs only,** because that is where they are enforced. A p95 limit is the worst
  baseline run times 2, and at least 100 ms. The floor keeps very fast groups from failing on noise.

| p95 limit, ms | `smoke` | `load` | `stress` |
|---|---:|---:|---:|
| catalog | 100 (floor) | 100 (floor) | not judged |
| auth | not judged | 100 (floor) | not judged |
| basket | 100 (floor) | 380 | not judged |
| checkout-data | not judged | 100 (floor) | not judged |
| order | not judged | 400 | not judged |

- **The basket and order limits for `load` come from a single outlier run** (run 3 above). The other
  two runs alone would have given 100 ms for both groups. We keep the outlier, because such a run can
  happen again and is not a problem of the shop.
- **At most 1 % of requests may fail in each group,** in every profile. It applies per group, so a
  broken checkout cannot hide behind thousands of catalogue requests.
- **p95 needs at least 20 requests.** With fewer it is just the slowest request. In `smoke` this
  leaves out three groups. `stress` is judged on failures only: slow responses are what it looks for.

## Consequences

- Pull requests stay fast, and a noisy runner cannot block a merge.
- A slowdown is found up to a week late, and only a large one. The catalogue normally answers within
  about 15 ms and has a limit of 100 ms. The limits for order and basket are about 10 and 20 times
  the p95 of the two normal runs.
- False alarms remain possible. One of three `load` runs was an outlier, and a worse one could exceed
  the limits. The `order` group sends about 55 requests per `load` run, so one failed order fails it.
- The `smoke` margin for the catalogue is smaller than the baseline suggests. Two later runs, made to
  check that limits are enforced ([passing](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/52317558474),
  [failing on purpose](https://github.com/vkrloff/python-automation-framework-showcase/actions/runs/52317558800)),
  had a p95 of 62 and 70 ms. The worst baseline value was 46 ms, and the limit is 100 ms.
- Think times are part of the load. Changing them, the user mix or a profile invalidates the baseline.
- **Review the limits after 6 to 8 scheduled runs** (about two months). Check first whether the
  outlier came back. If it did not, recalculate the basket and order limits without it. If it did,
  measure the disk activity to test the hypothesis above. Run artifacts expire after 90 days, so do
  not wait longer.
- Review them earlier if a scheduled run fails without a cause in the shop, or when the Juice Shop
  version or the runner image changes.

## Alternatives considered

- **Required check on pull requests:** adds minutes to every pull request, and a slow runner would
  block unrelated changes.
- **`smoke` profile on pull requests:** faster, but judges only two groups on response time and
  repeats what the API tests already check.
- **Report only, without limits:** nobody would look at a green run that got slower.
- **Compare each run with the previous one:** no fixed limits to maintain, but with this much
  variation between runners it needs many runs of history first.
- **A dedicated runner:** stable numbers and tighter limits, but a machine to pay for and maintain.
  Reconsider it if small slowdowns ever matter.
