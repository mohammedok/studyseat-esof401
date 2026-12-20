# Part 4 | Does a booking survive container replacement?

**Yes.** On 19 December 2026, the test reserved Q2, removed both containers and started them again with the same PostgreSQL volume. The new app still showed Q2 as booked. The original receipt could cancel it.

## Running on the laptop

Docker Desktop ran both services on Linux x86-64. The application used Python 3.13.18 and the database used PostgreSQL 17.12. From the project directory, the following command recorded the running containers.

```powershell
docker compose ps --format '{{.Name}}  {{.Health}}  {{.Ports}}'
```

```text
studyseat-app-1  healthy  127.0.0.1:8000->8000/tcp
studyseat-db-1  healthy  127.0.0.1:55432->5432/tcp
```

The original database container kept its ID and its `studyseat_pgdata` volume. Comparing all five booking rows before and after moving FastAPI into Docker found no changes. Four reservations were active. Chrome loaded six tables and 48 seats and opened Q2's review dialog without confirming a new booking. The health endpoint reported `ready` and `connected`. Metrics included `studyseat_requests_total`.

## Repeat the experiment

After installing the [development dependencies](../README.md#development-and-tests), run this from the project directory.

```powershell
.\.venv\Scripts\python.exe -m pytest -q -s tests/compose_smoke.py
```

The [test](../tests/compose_smoke.py) copies the files needed to build the app into a temporary directory. It creates its own credentials, Compose project and database volume. Docker allocates unused loopback ports so the main app can stay open. Both runs passed. The table records the second run.

| Step | Observed result |
|---|---|
| Start from an empty database | Both services healthy. App on port 55005, PostgreSQL on 55004. All 48 seats loaded. |
| Book Q2 for 20 December at 10:00 in Istanbul | HTTP 201. Request `075820691bcc40989ccc0be4fbbbd02e` matched one `booking_created` event. The reference and private code were absent from the logs. |
| Run `docker compose down` in the test project | The containers and network were removed. The test volume remained. |
| Run setup and `docker compose up --build -d --wait` again | The existing credentials were kept. Both services healthy on new ports 55007 and 55006. Q2 still appeared booked. |
| Attempt the same booking | HTTP 409 with Q4 as an alternative. |
| Cancel with the original receipt | HTTP 200. Q2 appeared available again. |
| Check metrics and clean up | The student request counter was present. The test removed its temporary containers, network and volume. |

The regular pytest suite also passed all 35 tests. The separate Docker test demonstrates that the original reservation is still usable across container replacement. A successful health check alone would only confirm that the app can reach the database and read the tables.

## Configuration worth explaining

- **Build input.** An early inspection found Windows Python cache files in the image. Allowing whole directories in `.dockerignore` had included their contents. Limiting the exceptions to the required file patterns removed those caches. Inspecting `/app` after the rebuild showed the runtime files and dependency list only.
- **Runtime permissions.** The app runs as user `studyseat` with UID 10001. Inspection confirmed a read-only root filesystem and all Linux capabilities dropped. PostgreSQL owns the writable data volume.
- **Startup order.** PostgreSQL must accept a TCP connection before the app starts. The app creates missing tables and seats, then checks its own readiness through `/health`. See the [architecture walkthrough](Architecture.md#what-happens-when-you-start-compose).
- **Tool choice.** Docker Desktop was already working on the Windows laptop. Compose let the same two-service definition run with fixed ports for students and temporary ports for testing. Using Podman here would have required setting up a second container runtime to demonstrate the same workflow.

The standard app writes JSON events to Docker. The [terminal instructions](../README.md#watch-a-request-in-the-terminal) show how to find a booking by request ID. Collect any events needed for a demonstration before removing the app container.
