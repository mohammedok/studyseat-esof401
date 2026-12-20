"""Verify log contents against actual HTTP responses, without using the live log file."""

import asyncio
import io
import json
import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

import psycopg
import pytest

from conftest import get, post, request
from studyseat import database
from studyseat.library import ISTANBUL
from studyseat.request_log import logger


@pytest.fixture
def stream():
    output = io.StringIO()
    handler = logging.StreamHandler(output)
    logger.addHandler(handler)
    try:
        yield output
    finally:
        logger.removeHandler(handler)


def event_for(stream, response):
    request_id = response.headers["X-Request-ID"]
    assert UUID(request_id).hex == request_id
    entries = [json.loads(line) for line in stream.getvalue().splitlines()]
    matches = [entry for entry in entries if entry["request_id"] == request_id]
    assert len(matches) == 1
    event = matches[0]
    assert event["route"] == response.request.url.path
    assert event["method"] == response.request.method
    assert event["status"] == response.status_code
    assert event["duration_ms"] >= 0
    assert datetime.fromisoformat(event["timestamp"]).tzinfo == timezone.utc
    return event


def test_competing_bookings_and_cancellation_have_separate_ids(db, stream):
    day = (datetime.now(ISTANBUL).date() + timedelta(days=1)).isoformat()
    payload = dict(action="book", day=day, start=10, seat="Q2", area="Q", power=True)

    async def compete():
        return await asyncio.gather(request("/bookings", payload), request("/bookings", payload))

    first, second = sorted(asyncio.run(compete()), key=lambda result: result.status_code)
    created = event_for(stream, first)
    conflict = event_for(stream, second)
    assert (created["status"], created["action"], created["level"]) == (201, "booking_created", "INFO")
    assert (conflict["status"], conflict["action"], conflict["level"]) == (409, "booking_conflict", "WARNING")
    assert conflict["alternative"] == "Q4"

    receipt = first.json()
    cancel = dict(action="cancel", code=receipt["code"], reference=receipt["reference"])
    rejected = event_for(stream, post({**cancel, "code": "wrong-private-code"}))
    assert rejected["action"] == "cancellation_rejected" and rejected["level"] == "WARNING"
    assert "seat" not in rejected
    released = event_for(stream, post(cancel))
    assert released["action"] == "booking_cancelled" and released["level"] == "INFO"
    for entry in (created, conflict, released):
        assert (entry["seat"], entry["day"], entry["start_hour"]) == ("Q2", day, 10)
    assert len(stream.getvalue().splitlines()) == 4
    assert len({e["request_id"] for e in (created, conflict, rejected, released)}) == 4
    for private in (receipt["reference"], receipt["code"], "wrong-private-code"):
        assert private not in stream.getvalue()


def test_bad_input_and_query_strings_are_not_logged(stream):
    bad = post({"action": "cancel", "code": "private-value"})
    query = get("/seats?day=invalid&code=private-value")
    for response in (bad, query):
        entry = event_for(stream, response)
        assert (entry["status"], entry["action"], entry["level"]) == (422, "invalid_request", "WARNING")
    assert "private-value" not in stream.getvalue()


def test_application_routes_are_logged_once_and_static_files_are_skipped(db, stream):
    for path, action in (("/seats", "seats_viewed"), ("/health", "health_checked"), ("/metrics", "metrics_read")):
        entry = event_for(stream, get(path))
        assert entry["level"] == "INFO" and entry["action"] == action
    get("/static/seats.js")
    assert len(stream.getvalue().splitlines()) == 3


@pytest.mark.parametrize("failure, status, action", [
    (psycopg.OperationalError, 503, "database_unavailable"),
    (RuntimeError, 500, "internal_error"),
])
def test_failure_has_an_id_and_does_not_expose_errors(monkeypatch, stream, failure, status, action):
    def offline():
        raise failure("private connection details")

    monkeypatch.setattr(database, "connect", offline)
    response = get("/health")
    entry = event_for(stream, response)
    assert (entry["status"], entry["action"], entry["level"]) == (status, action, "ERROR")
    assert entry["error_type"] == failure.__name__
    assert "private connection details" not in stream.getvalue() + response.text
