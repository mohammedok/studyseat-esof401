# StudySeat | ESOF401 project plan

StudySeat helps a student choose a place to study in a large, windowless university library. The [concept](StudySeat-Concept.md) describes the design assumptions. The [architecture guide](docs/Architecture.md) follows one seat choice through the code.

Each part has an acceptance check. The checkboxes below distinguish working features from planned work. Sample data and design targets do not count as measured results.

## Part 1 | Find and preview a seat

- [x] Set up Python, FastAPI, a local Git repository, a README and environment examples.
- [x] Model 48 seats at six long tables in Quiet study, Main hall and Shared tables.
- [x] Support date, two-hour session, area and outlet filters in map and list views.
- [x] Let a student select, clear, review or request a suggested seat without creating a reservation.
- [x] Check the application at desktop, tablet and phone widths.
- [x] Install WSL, enable Windows Virtual Machine Platform and restart Windows.
- [x] Verify the WSL default version, start Docker Desktop and run a disposable test container with both Docker Engine and Compose. See the [setup log](#local-container-prerequisite).

**Acceptance check.** Choose Quiet study and enable Power outlet. In an empty session Q2 and Q4 are selectable in the first row. Q1 and Q3 have no outlet. Choose Q2, switch views and verify the session details. The browser checks passed from 320 to 1440 pixels wide.

## Part 2 | Reserve and cancel

- [x] Add PostgreSQL tables for seats and reservations. Seed each seat once. A null cancellation timestamp identifies an active reservation.
- [x] Enforce a unique active booking per seat, date and slot. Reject past sessions and invalid requests.
- [x] Offer an available alternative that meets the original filters after a conflict. Ask the student to confirm it.
- [x] Issue a private cancellation code once, store only its digest and verify it with the reference. Keep the code out of URLs, logs and screenshots.

| Application route | Responsibility | Verified result |
|---|---|---|
| `GET /seats` | Display the selected session | 200 even if every seat is booked |
| `POST /bookings` | Send a JSON action to book or cancel | 201 on creation, 200 on cancellation, 409 on conflict |
| `GET /health` | Check database readiness | 200 when ready, 503 when unreachable |
| `GET /metrics` | Expose application measurements | Remain readable during a database outage |

All four routes are implemented. The site root is a convenience redirect and static files are served separately.

**Acceptance check passed.** Two browser sessions competed for Q2. One succeeded and the other offered Q4. A different slot remained available. Cancelling the first booking released Q2 for a new reservation. See the [verification record](docs/Part-2-checks.md).

## Part 3 | Test behavior and capture useful logs

- [x] Cover the schedule, layout, seat data and page responses with pytest.
- [x] Isolate each integration test in its own PostgreSQL schema. Cover creation, cancellation, invalid codes, rebooking, no alternatives and database failure.
- [x] Send two concurrent requests for the same seat and verify one success, one conflict and a single active reservation.
- [x] Log time, route, action, HTTP status, duration and request ID as JSON. Use INFO for success, WARNING for a conflict and ERROR for a failed database connection.

**Acceptance check passed.** All 35 tests passed twice without manual cleanup. The IDs on the confirmation, conflict and cancellation dialogs each matched a single JSON event. See the [Part 3 verification record](docs/Part-3-checks.md).

## Part 4 | Package with Docker

- [x] Create a [Dockerfile](Dockerfile) with pinned direct dependencies. Exclude local environments and secrets with [`.dockerignore`](.dockerignore).
- [x] Configure [docker-compose.yml](docker-compose.yml) for the app and PostgreSQL, with readiness checks and persistent storage. Monitoring and log services follow in Parts 6 and 7.
- [x] Document runtime variables in the [README](README.md#run-with-docker-compose) and [.env.example](.env.example). Keep actual credentials outside Git.

**Acceptance check passed.** Both services are healthy. In two isolated runs, a Q2 booking survived removal and recreation of both containers. A duplicate returned 409, offered Q4 and left the original receipt usable for cancellation. See the [Part 4 verification record](docs/Part-4-checks.md).

## Part 5 | Automate delivery

[Delivery, monitoring and logging results](docs/Verification.md) include the successful release, rejected test, controlled outages and measured timing.

- [x] Configure `.github/workflows/ci.yml` to build the Python package, run tests with a temporary database and package the application into a Docker image in that order.
- [x] Start the image in a temporary test environment, check readiness and submit a test booking. On success on the main branch, publish a versioned image to GitHub Container Registry.
- [x] Document how to return to the previous image. Distinguish a temporary deployment test from a persistent hosted service.

**Acceptance check passed.** Run 2 blocked packaging. Run 3 passed on the corrected branch. Run 4 published the image subsequently deployed in the lab.

## Part 6 | Monitor service health

- [x] Have Prometheus scrape `/metrics` through `prometheus.yml`. Provision Grafana dashboards and data sources from version-controlled files.
- [x] Chart student request rate, server error percentage, p95 latency in milliseconds and database readiness. Exclude health and metrics requests from student traffic.
- [x] Refresh database readiness independently of metrics collection. Test an alert after 30 seconds of database unavailability.
- [x] Generate repeatable searches, bookings, cancellations and conflicts on isolated data.

**Acceptance check passed.** All 300 baseline searches met the target. Twenty duplicate attempts left the 5xx count unchanged. Dashboard and scrape evidence were captured locally.

**Course connection.** The proposed service indicator is the fraction of seat searches that succeed within 300 ms. The proposed objective is at least 95% over five minutes of normal test traffic. Record the sample size and actual result. Compare p95 with the mean to reveal unusually slow responses.

## Part 7 | Diagnose an outage using Loki

- [x] Send JSON logs to Loki through Grafana Alloy. Search by request ID and filter WARNING and ERROR separately.
- [x] In an isolated environment, keep traffic running while stopping and restarting only PostgreSQL. Record evidence for the same time range across the tools.

| Experiment | Student experience | Expected evidence |
|---|---|---|
| Book Q2 | Confirmation | 201 and INFO |
| Request Q2 again | An alternative if available | 409 and WARNING |
| Stop PostgreSQL | Availability cannot be checked | 503 and ERROR, readiness falls, alert fires, metrics remain accessible |
| Restart PostgreSQL | Original reservation remains | Health returns to 200 and alert clears |
| Cancel and rebook Q2 | A new booking succeeds | 200 followed by 201 |

**Acceptance check passed.** The two controlled outages averaged 55.92 seconds to rebooking, including deliberate alert waits. Both trials preserved Q2, returned 503 for searches, and retained access to metrics.

## Part 8 | Reproduce and document

- [x] Follow the README from a fresh checkout. Start the full system, generate traffic, inspect metrics and logs, then shut it down.
- [x] Draw one final architecture diagram covering code delivery, student requests, database access, metrics and logs. Explain important configuration lines and a real setup problem in your own words.
- [x] Capture genuine screenshots showing your name or student ID in the application or tool. Review screenshots and Git history for secrets and cancellation codes.
- [x] Provide a public GitHub link and verify that it works without signing in.
- [x] Prepare a 10–15 page Word report named `Name_Surname_StudentID_ESOF401_Final.docx`. Include your name and student ID on the cover, explain any AI assistance accurately and follow the individual-work rules.

**Reproduction check passed.** A fresh public clone ran all six services, 37 tests and the [live stack check](scripts/verify_stack.py). The report and screenshots are kept private. Before submission, review the files, confirm the course rules on AI use, and explain the configuration decisions in your own words.

## Grading checklist

| Criterion | Points | Evidence |
|---|---:|---|
| Application and repository | 10 | Working service, health endpoint, logs, automated tests, public repository and README |
| Docker | 15 | Dockerfile and Compose configuration for the system |
| GitHub Actions | 15 | Version-controlled workflow and successful build, test and package stages |
| Prometheus and Grafana | 15 | Metrics endpoint, scrape configuration and a dashboard with at least two panels |
| End-to-end demonstration | 15 | Correlated pipeline, traffic, monitoring and log evidence |
| Architecture and configuration explanations | 15 | Diagram and explanations of key lines |
| Tool choice | 5 | Two or three sentences per phase comparing a relevant alternative |
| Reproducibility and report | 10 | Clean setup and complete Word report |
| Optional logging phase | Up to 5 | Working Loki setup, search and level filtering |

The three required phases account for 45 points. Prometheus and Grafana count together. The additional logging phase can bring the total up to the cap of 100. The assignment contributes 40 points to the course grade.

## Tool decisions to explain after testing

- **Docker and Compose versus Podman.** Compose gives this project one startup command for the service and dependencies. It also matches the example workflow students can demonstrate from the README.
- **GitHub Actions versus Jenkins.** The repository and workflow history can sit together on GitHub. This avoids maintaining a separate Jenkins server for one project.
- **Prometheus with Grafana versus Grafana alone.** Prometheus collects historical measurements directly from StudySeat. Grafana can query these measurements and show related log events alongside them.
- **Loki versus ELK.** The exercise needs searches across one service with structured log levels. Loki uses the existing Grafana interface and keeps the local setup small.

## Local container prerequisite

**Setup log, 19 December 2026.** Docker Desktop's per-user installer stopped because Virtual Machine Platform was disabled. Firmware virtualization was already on. Running `wsl --install --no-distribution` with administrator approval installed WSL 3.0.5.0 and enabled Virtual Machine Platform. After a Windows restart, Docker Desktop 4.103.0 installed successfully.

| Post-restart check | Observed result |
|---|---|
| Windows feature and WSL | Virtual Machine Platform enabled. WSL reports default version 2 with no separate Linux distribution installed. |
| Docker Desktop and Engine | Desktop running, Engine 29.10.2, Linux x86-64, context `desktop-linux`. |
| `docker run --rm hello-world` | Docker pulled the image and the test container printed `Hello from Docker!` |
| Docker Compose v5.8.1 | A single-service Compose test ran the same image with exit code 0 and left no test containers. |
| StudySeat | The local Python server returned HTTP 200 and 48 seats. All 14 automated tests passed. |

These initial checks established that the laptop could run Linux containers. The [Part 4 verification record](docs/Part-4-checks.md) covers the subsequent move from local Python to Docker Compose.

For a fresh installation, see the [Docker Desktop Windows guide](https://docs.docker.com/desktop/setup/install/windows-install/) and [Microsoft's WSL commands](https://learn.microsoft.com/en-us/windows/wsl/basic-commands#install). Docker Desktop supports multiple Linux backends. The WSL default version alone does not identify the backend running a particular container.

## Course references

- ESOF401 final assignment, pages 1–4, for requirements, grading, evidence and submission rules.
- Security, Patch Management and Performance Optimization, pages 7, 9 and 12, for testing, rollback and measurement.
- Maintenance Metrics and KPIs, pages 7, 8, 16, 35 and 36, for incident timing, service objectives and interpretation.
