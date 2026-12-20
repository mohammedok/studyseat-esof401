"""Opt-in Docker check. Run with python -m pytest -q -s tests/compose_smoke.py."""

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx

from studyseat.library import ISTANBUL

ROOT = Path(__file__).resolve().parents[1]


def test_compose_persistence(tmp_path):
    # Separate files, credentials, project, network, host ports and database volume.
    project = "studyseat-check-" + uuid4().hex[:12]
    for name in ("Dockerfile", ".dockerignore", "docker-compose.yml", "requirements.txt", ".env.example"):
        shutil.copy2(ROOT / name, tmp_path / name)
    shutil.copytree(ROOT / "monitoring", tmp_path / "monitoring")
    shutil.copytree(
        ROOT / "studyseat", tmp_path / "studyseat",
        ignore=shutil.ignore_patterns("__pycache__", ".env*"),
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith(("COMPOSE_", "POSTGRES_", "DB_"))}
    env.update(APP_PORT="0", DB_PORT="0")
    setup = [sys.executable, "-m", "studyseat.setup_db", "--env-only"]
    subprocess.run(setup, cwd=tmp_path, env=env, check=True)

    def compose(*args):
        command = ["docker", "compose", "--progress", "quiet", "-p", project, *args]
        return subprocess.check_output(command, cwd=tmp_path, env=env, encoding="utf-8").strip()

    def start():
        compose("up", "--build", "-d", "--wait", "--wait-timeout", "90", "app")
        print(compose("ps", "--format", "{{.Name}}  {{.Health}}  {{.Ports}}"))
        address = compose("port", "app", "8000")
        assert address.startswith("127.0.0.1:")
        return httpx.Client(base_url="http://" + address, trust_env=False, timeout=10)

    day = (datetime.now(ISTANBUL).date() + timedelta(days=1)).isoformat()
    session = {"day": day, "start": 10, "area": "Q", "power": True}
    booking = dict(session, action="book", seat="Q2")
    try:
        with start() as client:
            assert client.get("/health").json() == {"status": "ready", "database": "connected"}
            page = client.get("/seats", params=session).text
            assert page.count('data-code="') == 48 and "Q2, Quiet study, available" in page
            created = client.post("/bookings", json=booking)
            assert created.status_code == 201
            receipt = created.json()
            request_id = created.headers["X-Request-ID"]
            logs = compose("logs", "--no-log-prefix", "app")
            assert receipt["code"] not in logs and receipt["reference"] not in logs
            events = [json.loads(line) for line in logs.splitlines() if request_id in line]
            assert len(events) == 1 and events[0]["action"] == "booking_created"
            print(f"Booked Q2 for {day} at 10:00. HTTP 201, request {request_id}")

        # Replace both containers, retaining only the test project's named volume.
        compose("down")
        subprocess.run(setup, cwd=tmp_path, env=env, check=True)
        with start() as client:
            assert "Q2, Quiet study, booked" in client.get("/seats", params=session).text
            conflict = client.post("/bookings", json=booking)
            assert conflict.status_code == 409 and conflict.json()["alternative"] == "Q4"
            cancel = dict(action="cancel", reference=receipt["reference"], code=receipt["code"])
            assert client.post("/bookings", json=cancel).status_code == 200
            assert "Q2, Quiet study, available" in client.get("/seats", params=session).text
            assert "studyseat_requests_total" in client.get("/metrics").text
            print("Q2 survived recreation. Duplicate returned 409 with Q4. Original receipt released Q2.")
    finally:
        # This command always specifies the unique, disposable project above.
        compose("down", "--volumes", "--rmi", "local")
        (tmp_path / ".env").unlink()
