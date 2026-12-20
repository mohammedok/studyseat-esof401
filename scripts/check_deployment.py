"""Run only on the disposable CI deployment. Never print the cancellation credentials."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx

day = datetime.now(ZoneInfo("Europe/Istanbul")).date() + timedelta(days=1)
payload = dict(action="book", day=day.isoformat(), start=10, seat="Q2", area="Q", power=True)
with httpx.Client(base_url="http://127.0.0.1:8000", timeout=10, trust_env=False) as client:
    assert client.get("/health").json() == {"status": "ready", "database": "connected"}
    assert "Q2, Quiet study, available" in client.get("/seats", params=payload).text
    response = client.post("/bookings", json=payload)
    assert response.status_code == 201
    print("HTTP 201 for Q2, request", response.headers["x-request-id"])
    receipt = response.json()
    cancel = dict(action="cancel", reference=receipt["reference"], code=receipt["code"])
    assert client.post("/bookings", json=cancel).status_code == 200
    assert "studyseat_requests_total" in client.get("/metrics").text
    print("Readiness, booking, cancellation and metrics verified.")
