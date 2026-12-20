# How StudySeat works

Docker Compose runs six services. The browser talks to `app` on the laptop's port 8000. Inside the Compose network the app finds PostgreSQL using the service name `db`. Only PostgreSQL writes to the persistent booking volume. The other four services monitor the application and collect logs.

## From a commit to a request

```mermaid
flowchart TD
    Repo["GitHub push"] --> CI["Actions · build, test, package and verify"]
    CI -->|"Successful main push"| Registry["GHCR · versioned image"]
    Registry -->|"Explicit release selection"| B
    Repo -->|"Local source build"| B
    A["Browser · 127.0.0.1:8000"] -->|"GET /seats or POST /bookings"| B
    subgraph App["app container · Uvicorn on port 8000"]
    B["FastAPI · main.py"]
    B -->|"Date, time and alternative selection"| C["library.py"]
    B -->|"Read, reserve or cancel"| D["database.py · psycopg"]
    B -->|"Status and approved session fields"| L["request_log.py · one JSON event"]
    G["GET /health"] -->|"Check database access"| D
    H["GET /metrics"] --> I["In-process request counters and durations"]
    end
    D -->|"SQL to db:5432"| E[("db container · PostgreSQL")]
    E --- F[("Persistent volume · studyseat_pgdata")]
    B -->|"HTML for seats or JSON for bookings"| A
    L -->|"stdout"| T["docker compose logs app"]
    J["Local Python tests"] -->|"127.0.0.1:55432"| E
    I -->|"Scraped every 5 seconds"| P["Prometheus · rules and history"]
    D -->|"Background readiness probe"| P
    L -->|"Rotating JSON file"| Alloy["Alloy"]
    Alloy -->|"Level and timestamp"| Loki["Loki"]
    P -->|"PromQL"| Grafana["Grafana · local viewer"]
    Loki -->|"LogQL"| Grafana
```

The workflow tests its image on a temporary GitHub runner. The separate release override lets a local operator run that same image. A push does not update a student's laptop automatically. The [verification record](Verification.md) connects a successful release to a real conflict event.

## What happens when you start Compose

1. The [Dockerfile](../Dockerfile) installs the versions in [requirements.txt](../requirements.txt) before copying the app. Editing a template can reuse the dependency layer. The [build file list](../.dockerignore) excludes the private `.env`, Git history, local logs, tests and virtual environment.
2. [Compose](../docker-compose.yml) gives both services the same database name, role and password at runtime. PostgreSQL mounts `pgdata` and starts. The `pg_isready` probe checks that PostgreSQL accepts TCP connections.
3. Once `db` is healthy, `depends_on` allows the app to start. [The launcher](../studyseat/__main__.py) calls `database.initialize()` to create missing tables and seed missing seats. Repeating this operation preserves existing reservations.
4. Uvicorn listens on `0.0.0.0:8000` inside the container. The published address `127.0.0.1:8000` limits the browser connection to this laptop. Inside `app`, `127.0.0.1` points back to the application container. This is why the database connection uses `db:5432`.
5. Docker requests `/health` every 15 seconds after startup. FastAPI connects to the database, checks for seeded seats and queries the bookings table. A failed probe can mark the app unhealthy. It does not itself restart a running process. After a temporary database outage the next request opens a fresh connection.

The app runs as user `studyseat` with a read-only root filesystem, temporary `/tmp` and a writable event volume. Replacing it resets process counters. The PostgreSQL, Prometheus and Loki volumes preserve their own data. [The Part 4 experiment](Part-4-checks.md) checks booking persistence.

## What happens during a booking

### 1. The student chooses a time

Opening [the seat finder](http://127.0.0.1:8000/seats) sends a request to `GET /seats`. The root address redirects there. A date or time change sends a new request with `day` and `start` in the URL.

[The route](../studyseat/main.py) checks the dates and time slots using the Istanbul clock. A dated link may point to a session that has already passed. StudySeat then selects a valid session and displays a notice. A malformed query such as `start=abc` fails FastAPI validation.

### 2. Python answers a specific question

[The library module](../studyseat/library.py) defines the schedule and the initial floor plan. The app and the [local development setup](../studyseat/setup_db.py) use the same database initialization function.

The `seat_map` function in [database.py](../studyseat/database.py) joins each seat to an active booking for the chosen date and hour. The left join keeps all 48 seats visible, including those without a booking. An empty session starts with this first row.

| Seat | Available | Outlet | Result with Quiet study and Power outlet |
|---|---|---|---|
| Q1 | Yes | No | Filtered out |
| Q2 | Yes | Yes | Selectable |
| Q3 | Yes | No | Filtered out |
| Q4 | Yes | Yes | Selectable |

### 3. HTML becomes a floor plan

[The Jinja template](../studyseat/templates/seats.html) groups each section into tables of eight. Each button carries its seat code and outlet flag. Booked seats are disabled. [The stylesheet](../studyseat/static/styles.css) puts four seats on each side of a table and stacks the sections on small screens. The same buttons become list entries, so switching views keeps the selection.

### 4. The student clicks Q2

[The floor script](../studyseat/static/seats.js) checks which seats match the area and power filters. Clicking Q2 sets a JavaScript variable, highlights Q2 and fills the summary. [The booking script](../studyseat/static/bookings.js) opens the review dialog. At this point no seat is held.

| Action | New page request? | What happens to Q2? |
|---|---|---|
| Switch between map and list | No | It stays selected. |
| Choose Main hall | No | It clears because Q2 belongs to Quiet study. |
| Change the time | Yes | A new session loads and the choice clears. |
| Refresh the page | Yes | The URL restores the filters. The choice clears. |
| Review booking | No | The browser shows a preview. |
| Confirm booking | Yes, a JSON POST | PostgreSQL decides whether the booking succeeds. |

**Verify it yourself.** Open the browser's Network panel. Choosing an area, clicking Q2 and reviewing it use the data already on the page. Changing the time requests a new document. Confirming sends a JSON request to `/bookings`. Keep the response body private because it contains the one-time code.

### 5. Two students confirm Q2 together

Both tabs can display the same free seat. A check in the browser alone would allow both tabs to proceed. The decisive rule is the partial unique index in [schema.sql](../studyseat/schema.sql).

```sql
CREATE UNIQUE INDEX IF NOT EXISTS one_active_booking
    ON bookings (study_day, start_hour, seat_code)
    WHERE cancelled_at IS NULL;
```

Only rows with no cancellation timestamp participate in the index. The first insert succeeds and returns HTTP 201. The competing insert uses `ON CONFLICT ... DO NOTHING` and returns no row. FastAPI then reads current availability, respects the original filters and returns HTTP 409 with an alternative, or no alternative if all matching seats are taken. Reviewing Q4 requires a separate confirmation and the same database rule applies again.

### 6. The student cancels

The server issues a public booking reference and a random private code. The database stores only the code's SHA-256 digest. A single SQL update checks the reference, code digest, active state and start time, then sets `cancelled_at`. The row leaves the unique index. Q2 can now be booked again, and the previous credentials cannot cancel the new booking.

## What a failure looks like

| Situation | Observable response |
|---|---|
| All seats booked | The search returns HTTP 200 with zero free seats. |
| Another student got Q2 first | The booking returns HTTP 409. |
| PostgreSQL unreachable | Searches, writes and readiness return HTTP 503. |
| PostgreSQL down but FastAPI running | `GET /metrics` still returns HTTP 200 from memory. |

The application counts requests and measures response time for the seat and booking routes. It excludes health checks, metrics scrapes and static files. A background task checks the database and sleeps five seconds between checks. The endpoint `/metrics` reads memory so a failed SQL connection does not block the scrape.

The [scrape configuration](../monitoring/prometheus.yml) reads the counters, histogram and readiness gauge every five seconds. [Alert rules](../monitoring/alerts.yml) distinguish a failed scrape from an unavailable database. Each condition must persist for 30 seconds. The [health dashboard](../monitoring/grafana/dashboards/overview.json) divides 5xx rates by total student request rates and estimates p95 using histogram buckets. A 409 adds to the denominator only. The five-minute search indicator divides successful searches within 300 ms by all seat searches.

The [monitoring image definitions](../monitoring/Dockerfile) copy each tool's configuration into its own pinned image. This removed a dependency on Windows folder sharing. [Provisioning](../monitoring/grafana/provisioning) sets up both data sources and the dashboard directory on startup.

## How a request reaches the terminal

Docker captures stdout. A rotating JSON Lines file also feeds [Alloy](../monitoring/config.alloy) through a read-only mount. Alloy uses the original event time, indexes the level and forwards the full event to [Loki](../monitoring/loki.yml). IDs remain searchable in the event body. Loki stores a week of local logs. See [Request investigation](../monitoring/grafana/dashboards/logs.json) for the level and ID filters.

1. The `observe` middleware in [main.py](../studyseat/main.py) starts a timer for each of the four application routes.
2. A route stores the action and approved session fields on `request.state`. Each simultaneous request has its own state. Successful cancellation details come from the database row that was released.
3. [request_log.py](../studyseat/request_log.py) generates a fresh ID, sets the `X-Request-ID` response header and logs one JSON object containing that ID, the HTTP result and elapsed time. The code selects individual fields so private credentials, raw bodies, query strings and exception messages stay out of the event.
4. [bookings.js](../studyseat/static/bookings.js) displays the same ID on booking and cancellation responses. Using the ID, you can find the exact request in the log even if several students tried the same seat at the same time.

The launcher disables Uvicorn's duplicate access records. Docker captures the app's standard output. Use `docker compose logs --follow --no-log-prefix app` to watch new events. When launched directly with Python, the server also appends each line to `output/studyseat.jsonl`. Static images, scripts and stylesheets are excluded. A study session uses Istanbul time, while event timestamps use UTC.
