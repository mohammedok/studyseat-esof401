# Delivery and observability results

Measurements were collected on 20 December 2026. Times below use Istanbul local time. The experiment used its own database and ports. The [README](../README.md) contains the commands.

## Delivery

| GitHub Actions run | Result |
|---|---|
| [Initial main run](https://github.com/mohammedok/studyseat-esof401/actions/runs/50587711296) | Tests and deployment verification passed. The registry denied the first push. |
| [Deliberate failure](https://github.com/mohammedok/studyseat-esof401/actions/runs/50587768655) | The demo branch expected 49 seats. The test failed and packaging was skipped. |
| [Corrected branch](https://github.com/mohammedok/studyseat-esof401/actions/runs/50587879587) | Changing the expected capacity to 48 let packaging and deployment run. Branch builds skip publication. |
| [Successful main release](https://github.com/mohammedok/studyseat-esof401/actions/runs/50587901648) | All 37 tests passed. The temporary app returned 201 for Q2. The receipt was cancelled and the tested Linux amd64 image was published. |

The successful revision added source and revision labels and selected the Linux amd64 manifest explicitly. These changes worked together. The first error message did not isolate a single cause. A local pull returned `sha256:9244cbc98bd3b4f29d84a54ee8f85573ebc0825d9a7b71b48770b864deb119d5`, matching the runner. The lab started the published image using [the release override](../compose.release.yml). At 08:55:56 its Q2 conflict had ID `8a3713d302954e3e805a3c1f81956c44` in both Docker and Loki.

## Five-minute baseline

From 08:46:04 to 08:51:04 the client sent one search per second and 20 cycles of booking, duplicate and cancellation. All 300 searches returned 200 within 300 ms as measured by the application. The measured fraction was 100%, above the proposed 95% target for this sample. The client measured a mean of 18.69 ms and a nearest-rank p95 of 24.71 ms. These include local HTTP transport. Grafana uses a separate bucket-based server estimate for all student routes.

Each duplicate produced 409 and suggested Q4. The 5xx count did not change. These local sequential results cannot establish capacity under campus traffic.

## Repeated outage

| Trial | Stop requested | Alert observed | New booking | Alert cleared | Time to rebook |
|---|---|---|---|---|---:|
| 1 | 08:51:08 | 08:51:52 | 08:51:59 | 08:52:12 | 51.51 s |
| 2 | 08:52:12 | 08:53:06 | 08:53:13 | 08:53:27 | 60.32 s |

The mean was 55.92 seconds across two controlled incidents. Timing began immediately before stopping PostgreSQL and ended at the first successful replacement booking. This includes the wait for alert firing, an intentional six-second hold, startup, persistence verification and cancellation. It measures the full exercise. The 30-second rule begins when Prometheus sees the failed condition. Probing, scraping, evaluation and client polling add time.

In each trial `/health` and `/seats` returned 503 while `/metrics` returned 200. The original Q2 booking survived. The script cancelled it and received HTTP 201 for the same seat. Both alerts cleared. Search the first trial between 08:49:20 and 08:51:56 in the lab's Grafana log dashboard or use these LogQL expressions.

```logql
{service_name="studyseat",level="WARNING"} |= "booking_conflict"
{service_name="studyseat",level="ERROR"} |= "database_unavailable"
{service_name="studyseat"} |= "64c1e76460e444e7bcc731f6e9d6e1c3"
```

New runs produce different IDs. The [experiment](../scripts/experiment.py) saves them locally under `output/evidence`. The report and personal evidence stay outside the public repository.

## Reproduction from a clean checkout

An unauthenticated clone of [revision 9e6a3f7](https://github.com/mohammedok/studyseat-esof401/commit/9e6a3f7) ran in a separate Compose project with unused host ports, its own random password and a new virtual environment. All six services started. All 37 tests passed in 3.91 seconds. The [live stack check](../scripts/verify_stack.py) confirmed readiness, 48 seats, a healthy scrape target, two provisioned dashboards and the same request ID in the HTTP header and Loki. The disposable copy was shut down after verification.

The [delivery viewer](../scripts/delivery_view.py) renders actual GitHub Actions job results in an ignored local file. The failed and corrected branch runs remain linked above. The repository contains no student number or report.
