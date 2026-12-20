import asyncio
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path
from time import perf_counter
from typing import Annotated, Literal

import psycopg
from fastapi import Body, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

from . import database
from .library import AREAS, ISTANBUL, alternative, available_dates, remaining_starts
from .request_log import log_request, session_details

BASE = Path(__file__).resolve().parent
db_ready = Gauge("studyseat_database_ready", "Last independent schema check (1 ready, 0 unavailable)")


def schema_ready():
    with database.connect() as conn:
        seeded = conn.execute("SELECT EXISTS (SELECT 1 FROM seats)").fetchone()[0]
        conn.execute("SELECT reference FROM bookings LIMIT 0")
    return seeded


def update_readiness():
    try:
        ready = schema_ready()
    except psycopg.Error:
        ready = False
    db_ready.set(int(ready))


async def poll_database():
    while True:
        await asyncio.to_thread(update_readiness)
        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app):
    async with asyncio.TaskGroup() as group:
        probe = group.create_task(poll_database())
        try:
            yield
        finally:
            probe.cancel()


app = FastAPI(title="StudySeat", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
templates = Jinja2Templates(directory=BASE / "templates")
requests = Counter("studyseat_requests", "Student requests", ["route", "status"])
latency = Histogram("studyseat_duration_seconds", "Student request duration", ["route"])
fast_searches = Counter("studyseat_fast_searches", "Successful /seats searches within 300 ms")
# Start these series at zero so the first event is visible in rate calculations.
for route in ("/seats", "/bookings"):
    for status in ("200", "503"):
        requests.labels(route, status)
    latency.labels(route)
for status in ("201", "409"):
    requests.labels("/bookings", status)


class Book(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["book"]
    seat: str = Field(pattern=r"^[QMT]([1-9]|1[0-6])$")
    day: date
    start: StrictInt
    area: Literal["", "Q", "M", "T"] = ""
    power: StrictBool = False


class Cancel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["cancel"]
    reference: str = Field(min_length=1, max_length=64)
    code: str = Field(min_length=1, max_length=64, repr=False)


@app.middleware("http")
async def observe(request: Request, call_next):
    path = request.url.path
    if path not in ("/seats", "/bookings", "/health", "/metrics"):
        return await call_next(request)
    started = perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:
        # Return a traceable error without exposing database or request details.
        request.state.action = "internal_error"
        request.state.error_type = type(exc).__name__
        response = JSONResponse({"detail": "An internal error occurred."}, 500)
    elapsed = perf_counter() - started
    if path in ("/seats", "/bookings"):
        requests.labels(path, str(response.status_code)).inc()
        latency.labels(path).observe(elapsed)
        if path == "/seats" and response.status_code == 200 and elapsed <= 0.300:
            fast_searches.inc()
    log_request(request, response, elapsed)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, exc: RequestValidationError):
    # Avoid reflecting a private cancellation code in validation errors.
    request.state.action = "invalid_request"
    return JSONResponse({"detail": "Check the submitted fields and try again."}, status_code=422)


@app.exception_handler(psycopg.OperationalError)
@app.exception_handler(psycopg.errors.UndefinedTable)
async def unavailable(request: Request, exc: psycopg.Error):
    request.state.action = "database_unavailable"
    request.state.error_type = type(exc).__name__
    if request.url.path == "/seats":
        return templates.TemplateResponse(request, "unavailable.html", status_code=503)
    return JSONResponse({"detail": "Database unavailable. Please try again shortly."}, status_code=503)


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/seats")


@app.get("/seats", response_class=HTMLResponse)
def seats(request: Request, day: date | None = None, start: int | None = None,
          area: str = "", power: bool = False):
    now = datetime.now(ISTANBUL)
    days = available_dates(now)
    selected_day = day if day in days else days[0]
    times = remaining_starts(selected_day, now)
    selected_time = start if start in times else times[0]
    session_details(request, selected_day, selected_time)
    with database.connect() as conn:
        layout = database.seat_map(conn, selected_day, selected_time)
    request.state.action = "seats_viewed"
    return templates.TemplateResponse(
        request, "seats.html",
        {
            "today": now.date(), "days": days, "day": selected_day,
            "times": times, "start": selected_time, "areas": AREAS,
            "area": area if area in AREAS else "", "power": power,
            "layout": layout,
            "adjusted": (day is not None and day != selected_day)
                        or (start is not None and start != selected_time),
        },
    )


@app.post("/bookings")
def bookings(request: Request, payload: Annotated[Book | Cancel, Body(discriminator="action")]):
    if isinstance(payload, Cancel):
        with database.connect() as conn:
            row = database.cancel(conn, payload.reference, payload.code)
        if not row:
            request.state.action = "cancellation_rejected"
            return JSONResponse({"detail": "No upcoming booking matches this reference and code."}, 404)
        session_details(request, row[1], row[2], row[0])
        request.state.action = "booking_cancelled"
        return {"seat": row[0], "day": row[1], "start": row[2], "status": "cancelled"}

    now = datetime.now(ISTANBUL)
    request.state.action = "booking_rejected"
    if payload.day not in available_dates(now) or payload.start not in remaining_starts(payload.day, now):
        return JSONResponse({"detail": "Choose an available future session."}, 422)

    session_details(request, payload.day, payload.start, payload.seat)
    with database.connect() as conn:
        seat = conn.execute("SELECT area, outlet FROM seats WHERE code = %s", (payload.seat,)).fetchone()
        if not seat or (payload.area and seat[0] != payload.area) or (payload.power and not seat[1]):
            return JSONResponse({"detail": "Choose a seat that matches the filters."}, 422)
        saved = database.reserve(conn, payload.seat, payload.day, payload.start)
        if not saved:
            layout = database.seat_map(conn, payload.day, payload.start)
            replacement = alternative(layout, payload.seat, payload.area, payload.power)
            request.state.action = "booking_conflict"
            request.state.alternative = replacement
            return JSONResponse({"detail": "This seat was just booked.", "alternative": replacement}, 409)

    reference, code = saved
    request.state.action = "booking_created"
    return JSONResponse({
        "status": "confirmed", "reference": reference, "code": code, "seat": payload.seat,
        "day": payload.day.isoformat(), "start": payload.start,
    }, 201)


@app.get("/health")
def health(request: Request):
    if not schema_ready():
        request.state.action = "database_empty"
        return JSONResponse({"status": "unavailable", "database": "empty"}, 503)
    request.state.action = "health_checked"
    return {"status": "ready", "database": "connected"}


@app.get("/metrics")
def metrics(request: Request):
    request.state.action = "metrics_read"
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
