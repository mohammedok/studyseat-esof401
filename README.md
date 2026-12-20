# StudySeat

StudySeat lets students compare and reserve 48 seats in a university library in Istanbul. Each reservation covers a two-hour session. Docker Compose runs FastAPI and PostgreSQL together on your computer. The floor plan is illustrative. Reservations have no effect on a university system.

![StudySeat floor plan with six tables in a windowless library](docs/seat-map.png)

## Run with Docker Compose

Start Docker Desktop with Linux containers, or use Docker Engine with the Compose plugin. The tested versions were Engine 29.10.2 and Compose 5.8.1. Run the commands below from the directory containing [docker-compose.yml](docker-compose.yml). If the Part 3 Python server is still running, stop it first to free port 8000.

**First use only.** With Python 3.13, generate a private `.env`. This step uses the Python standard library and leaves an existing file untouched. On macOS or Linux you may need `python3`.

```powershell
python -m studyseat.setup_db --env-only
```

Without Python, copy [.env.example](.env.example) to `.env` and fill in `POSTGRES_PASSWORD` with a unique random value before starting. A blank password stops Compose. Keep the original file for as long as you use the database. Changing the value in `.env` alone cannot change an existing database password.

**Start or rebuild.** Compose waits for both services to pass their health checks.

```powershell
docker compose up --build -d --wait
docker compose ps
```

Open [StudySeat](http://127.0.0.1:8000/seats). Check [readiness](http://127.0.0.1:8000/health) for `ready` and `connected`, or view [application metrics](http://127.0.0.1:8000/metrics). Both containers should show `healthy`. Docker Desktop groups them under **studyseat**.

Use `docker compose stop` to pause both services or `docker compose down` to remove the containers and network. The named `studyseat_pgdata` volume keeps the reservations. **Deleting the volume destroys the booking history.** Start again with the same command above.

| Variable | Default or source | Purpose |
|---|---|---|
| `APP_PORT` | `8000` | Browser port on this computer. If occupied, set a different port in `.env` and adjust the links above. |
| `DB_HOST`, `DB_PORT` | `127.0.0.1`, `55432` | Address used by local Python tools. Compose publishes PostgreSQL to this laptop on `DB_PORT`. Inside Docker, FastAPI always uses `db:5432`. |
| `POSTGRES_DB`, `POSTGRES_USER` | `studyseat` for both | Database and role created on first startup. |
| `POSTGRES_PASSWORD` | Generated locally or supplied privately | Required by both services. Keep `.env` out of Git, screenshots and the image. |

## Try a reservation in two tabs

1. Select a future session with Q2 and Q4 available. Choose **Quiet study** and turn on **Power outlet**. Open the resulting URL in another tab.
2. Select Q2 in both tabs and click **Review booking**. Confirm in the first tab.
3. **Save the reference and cancellation code before closing the dialog.** The private code appears only once. Keep it out of screenshots. There is no account-based recovery.
4. Confirm Q2 in the second tab. It should offer Q4 if available. Reviewing an alternative leaves it free until you confirm.
5. Use **Cancel booking** with your saved details before the session starts. Reload the other tab to see Q2 available again. If you confirmed Q4, cancel it separately.

The map is a snapshot taken at page load. A seat is secured only when the database accepts the confirmation. Filters and session choices are shareable via the address bar. References and cancellation codes stay out of the URL.

## Watch a request in the terminal

Run this in PowerShell from the project folder. It follows booking and cancellation requests, filtering out Docker's periodic health checks. Ctrl+C stops the viewer and leaves the services running.

```powershell
docker compose logs --follow --tail 30 --no-log-prefix app | Select-String -SimpleMatch '/bookings'
```

Confirm a booking and copy the **Request ID** shown at the bottom of the dialog. To find the event, run the following commands from the project folder in another window or after stopping the viewer.

```powershell
$requestId = Read-Host "Paste the request ID"
docker compose logs --no-log-prefix app | Select-String -SimpleMatch $requestId
```

Look for `booking_created` (201), `booking_conflict` (409) or `booking_cancelled` (200). Each request has its own ID. Use the booking reference and private code only in the cancellation form. See [Part 3 verification](docs/Part-3-checks.md) for sample events. Docker logs belong to the current container and disappear when it is removed.

## Development and tests

For the automated tests, keep PostgreSQL running and install the development dependencies locally with Python 3.13. On Linux or macOS, use `python3 -m venv .venv` followed by `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Each database test uses its own temporary schema. Tests cover concurrent bookings, alternatives, cancellation, malformed input, full sessions, database failure and logging. See [Part 2 verification](docs/Part-2-checks.md) for browser checks.

The separate [Docker test](tests/compose_smoke.py) starts a fresh copy under a unique project name. It books Q2, recreates both containers, verifies the booking and cancels it. It cleans up its own temporary volume. See the [Part 4 results](docs/Part-4-checks.md).

```powershell
.\.venv\Scripts\python.exe -m pytest -q -s tests/compose_smoke.py
```

To run the Python server directly while developing, stop the app container with `docker compose stop app`, then run `.\.venv\Scripts\python.exe -m studyseat.setup_db` and `.\.venv\Scripts\python.exe -m studyseat`. Only this mode appends events to `output/studyseat.jsonl`. Stop it with Ctrl+C before starting Compose again.

## Read the project

- [Architecture walkthrough](docs/Architecture.md) explains which changes contact the server and which stay in the browser.
- [Library concept](StudySeat-Concept.md) describes the room, student journey and assumptions.
- [Eight-part project plan](ESOF401-Plan.md) tracks progress, test criteria and the evidence required for the assignment.

This is an independent ESOF401 student project. The floor plan, hours and seat inventory are illustrative.
