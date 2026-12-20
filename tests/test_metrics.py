import psycopg

from conftest import get
from studyseat import database, main


def test_background_readiness_and_scrape_are_independent(db, monkeypatch):
    main.update_readiness()
    assert "studyseat_database_ready 1.0" in get("/metrics").text

    def offline():
        raise psycopg.OperationalError("offline")

    monkeypatch.setattr(database, "connect", offline)
    main.update_readiness()
    assert get("/health").status_code == 503
    metrics = get("/metrics")
    assert metrics.status_code == 200
    assert "studyseat_database_ready 0.0" in metrics.text


def test_only_student_routes_are_counted(db):
    get("/seats")
    get("/health")
    lines = get("/metrics").text.splitlines()
    counts = [line for line in lines if line.startswith("studyseat_requests_total{")]
    assert counts and all('/seats' in line or '/bookings' in line for line in counts)
    assert any(line.startswith("studyseat_fast_searches_total ") for line in lines)
