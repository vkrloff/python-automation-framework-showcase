# Load testing

[Locust](https://locust.io) runs virtual customers against Juice Shop through the same API clients and
models as the tests. A run ends with a verdict: response times and failures per endpoint group, compared
with fixed limits.

Load tests are not a pull request check. They run every Monday and on demand. The reasons, the baseline
numbers and the origin of the limits are in [ADR 0003](adr/0003-load-tests-do-not-gate-prs.md).

## Run it

```bash
docker compose up -d --force-recreate --wait
uv run locust -f load/locustfile.py --headless --only-summary --stop-timeout 15 \
  --load-profile smoke --html load/reports/report.html --csv load/reports/stats
```

Recreate the container before every run. Orders take products from stock, and the product search gets
slower as registered users pile up. Restarting resets the database.

In CI:

```bash
gh workflow run load.yml -f profile=stress
```

The job summary shows the verdict. The `load-report` artifact has the HTML report, the CSV files and
the CPU use of Juice Shop.

| Exit code | Meaning |
|---:|---|
| 0 | Passed |
| 1 | A limit was exceeded, or a scenario is broken |
| 3 | Invalid run, for example no stock left or no connection at the start. It says nothing about the shop |

## Profiles

| Profile | Load | Judged on |
|---|---|---|
| `smoke` (local default) | 20 users for 1 minute | failures; p95 of catalog and basket |
| `load` (weekly) | up to 40 users in 1 minute, then 5 minutes at 40 | failures; p95 of every group |
| `stress` | 40 to 200 users in five steps of 2 minutes | failures only |

`stress` looks for the point where throughput stops growing. In the baseline runs it **did not reach
saturation up to 200 users**. The 40 users of `load` are therefore a chosen level, not a share of a
measured capacity.

## Users and think time

| User | Share | Pause after each step | What they do |
|---|---:|---:|---|
| Anonymous browser | 70 % | 2 to 5 s | product list, search, reviews |
| Shopper | 25 % | 3 to 7 s | search, add an item, view the basket, remove the item |
| Checkout customer | 5 % | 4 to 8 s | add an item, choose delivery, order, track the order |

**A user count means nothing without the pause.** A user who pauses 5 seconds sends about one request
every 5 seconds, however fast the shop is. Forty of our users send about 10 requests per second; without
pauses the same forty would send as many as the shop can answer. Always quote users, think time and
requests per second together, as the summary does.

The pauses are assumptions, not measured customer behaviour. They are part of the load, so changing them
invalidates the limits.

User counts are multiples of 20, the smallest number that splits exactly by share (14, 5 and 1).

## Test data

- Every shopper and checkout customer registers its own account through the API.
- Orders use products without a per-user limit, one unit at a time, and never the last units in stock.
  If the stock is used up, the run is invalid instead of failed.
- Adding a product that is already in the basket answers 500, so each basket scenario first removes what
  an interrupted one left behind.

## Limits

Limits are defined in [`thresholds.py`](../src/framework/performance/thresholds.py). A p95 limit is the
worst baseline run times 2, and at least 100 ms. In each group at most 1 % of requests may fail.

- **The basket and order limits of `load` (380 and 400 ms) come from a single outlier run.** Slow disk
  access on that runner may have caused it. That is a hypothesis, not a proven cause.
- **Review the limits after 6 to 8 scheduled runs,** starting with these two.

To renew the baseline, run each profile at least three times **in CI**, not locally:

```bash
for n in 1 2 3; do gh workflow run load.yml -f profile=load; done
```

Then enter the highest p95 of each group in `WORST_BASELINE_P95_MS`, update the expected limits in
[`test_performance.py`](../tests/unit/test_performance.py), and record the runs in an ADR.

## Schedule

GitHub disables scheduled workflows in public repositories after 60 days without repository activity.
If the Monday runs stop, enable the workflow again under **Actions → Load tests**.

## Code

- [`load/`](../load) has the Locust users, the load shape and the hooks. Only this folder imports
  Locust: the import patches the whole Python process with gevent, which must not happen in pytest.
- [`framework/performance`](../src/framework/performance) has everything else: profiles, product choice,
  limits, verdict and summary. It does not import Locust and has unit tests.
