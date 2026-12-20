import asyncio
import hashlib
from datetime import datetime, timedelta

import psycopg
import pytest

from conftest import get, post, request
from studyseat import database
from studyseat.library import ISTANBUL, OUTLETS


@pytest.fixture
def booking(db):
    day = datetime.now(ISTANBUL).date() + timedelta(days=1)
    return dict(action="book", seat="Q2", day=day.isoformat(), start=10, area="Q", power=True)


def cancellation(receipt):
    return dict(action="cancel", reference=receipt["reference"], code=receipt["code"])


def test_book_cancel_and_rebook(booking):
    first = post(booking)
    assert first.status_code == 201
    assert first.headers["cache-control"] == "no-store"
    receipt = first.json()
    cancel = cancellation(receipt)
    database.initialize()
    with database.connect() as conn:
        digest = conn.execute("SELECT cancel_digest FROM bookings").fetchone()[0]
        assert digest == hashlib.sha256(receipt["code"].encode()).digest()
    path = f"/seats?day={booking['day']}&start=10"
    page = get(path)
    assert "Q2, Quiet study, booked" in page.text
    assert receipt["reference"] not in page.text and receipt["code"] not in page.text
    assert "Q2, Quiet study, available" in get(path.replace("=10", "=12")).text
    assert post({**cancel, "code": "not-the-code"}).status_code == 404
    assert post(booking).status_code == 409
    assert post(cancel).status_code == 200
    assert "Q2, Quiet study, available" in get(path).text
    assert post(booking).status_code == 201
    assert post(cancel).status_code == 404
    assert post(booking).status_code == 409


def test_simultaneous_bookings(booking):
    async def compete():
        return await asyncio.gather(request("/bookings", booking), request("/bookings", booking))

    winner, other = sorted(asyncio.run(compete()), key=lambda result: result.status_code)
    assert [winner.status_code, other.status_code] == [201, 409]
    assert other.json()["alternative"] == "Q4"
    assert "code" not in other.json()
    with database.connect() as conn:
        active = conn.execute("SELECT seat_code FROM bookings WHERE cancelled_at IS NULL").fetchall()
        assert active == [("Q2",)]
    assert post({**booking, "seat": other.json()["alternative"]}).status_code == 201


def test_no_alternative_when_area_with_outlets_is_full(booking):
    for n in OUTLETS["Q"]:
        assert post({**booking, "seat": f"Q{n}"}).status_code == 201
    response = post(booking)
    assert response.status_code == 409
    assert response.json()["alternative"] is None


def test_full_session_is_still_a_successful_search(booking):
    with database.connect() as conn:
        for area in OUTLETS:
            for n in range(1, 17):
                assert database.reserve(conn, f"{area}{n}", booking["day"], 10)
    page = get(f"/seats?day={booking['day']}&start=10")
    assert page.status_code == 200
    assert page.text.count('class="seat busy"') == 48
    assert get("/health").status_code == 200


def test_started_reservation_cannot_be_cancelled(booking):
    with database.connect() as conn:
        reference, code = database.reserve(conn, "Q2", "2000-01-01", 8)
    assert post(dict(action="cancel", reference=reference, code=code)).status_code == 404


@pytest.mark.parametrize("change", [
    {"day": "2000-01-01"}, {"day": "2099-01-01"}, {"start": 11}, {"start": 22},
    {"seat": "Q17"}, {"seat": "Q1"}, {"area": "T"}, {"action": "invalid"},
])
def test_reject_invalid_or_mismatched_input(booking, change):
    assert post({**booking, **change}).status_code == 422


def test_invalid_body_does_not_echo_code():
    response = post({"action": "cancel", "code": "private-test-only"})
    assert response.status_code == 422
    assert "private-test-only" not in response.text


def test_health_and_metrics_during_outage(booking, monkeypatch):
    assert get("/health").status_code == 200

    def offline():
        raise psycopg.OperationalError("private database message")

    monkeypatch.setattr(database, "connect", offline)
    for response in (get("/health"), get("/seats"), post(booking)):
        assert response.status_code == 503
        assert "private database message" not in response.text
    metrics = get("/metrics")
    assert metrics.status_code == 200
    assert 'studyseat_requests_total{route="/bookings",status="503"}' in metrics.text
