"""Isolated StudySeat lab. Requires the development dependencies and Docker."""

import argparse
import json
import math
import os
import secrets
import statistics
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from prometheus_client.parser import text_string_to_metric_families

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "evidence"
SETTINGS = ROOT / "output" / ".env.demo"
PORTS = {"APP_PORT": 18000, "DB_PORT": 55433, "PROMETHEUS_PORT": 19090,
         "LOKI_PORT": 13100, "GRAFANA_PORT": 13000}
CLIENT = httpx.Client(base_url="http://127.0.0.1:18000", timeout=10, trust_env=False)


def compose(*args):
    command = ["docker", "compose", "--env-file", str(SETTINGS), "-p", "studyseat-lab",
               "-f", str(ROOT / "docker-compose.yml"), *args]
    env = {k: v for k, v in os.environ.items() if k not in PORTS and
           not k.startswith(("COMPOSE_", "POSTGRES_", "DB_"))}
    return subprocess.check_output(command, cwd=ROOT, env=env, encoding="utf-8").strip()


def start_lab():
    if not SETTINGS.exists():
        with SETTINGS.open("x", encoding="ascii") as file:
            print("POSTGRES_PASSWORD=" + secrets.token_hex(24), file=file)
            for key, port in PORTS.items():
                print(f"{key}={port}", file=file)
    compose("up", "--build", "-d", "--wait", "--wait-timeout", "120")
    print(compose("ps"))


def verify_lab():
    for service, internal, expected in [("app", 8000, 18000), ("db", 5432, 55433),
                                        ("prometheus", 9090, 19090), ("loki", 3100, 13100)]:
        if compose("port", service, str(internal)) != f"127.0.0.1:{expected}":
            raise RuntimeError(f"Unexpected {service} port. Stopping the experiment.")
    CLIENT.get("/health").raise_for_status()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def save(name, result):
    (OUT / (name + ".json")).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(name, result, flush=True)


def session():
    day = datetime.now(ZoneInfo("Europe/Istanbul")).date() + timedelta(days=1)
    return dict(day=day.isoformat(), start=10, area="Q", power=True)


def counters():
    data = CLIENT.get("/metrics").raise_for_status().text
    values = dict(errors=0, searches=0, fast=0)
    for family in text_string_to_metric_families(data):
        for sample in family.samples:
            if sample.name == "studyseat_fast_searches_total":
                values["fast"] = int(sample.value)
            if sample.name == "studyseat_requests_total":
                if sample.labels["status"].startswith("5"):
                    values["errors"] += int(sample.value)
                if sample.labels["route"] == "/seats":
                    values["searches"] += int(sample.value)
    return values


def reserve(slot):
    response = CLIENT.post("/bookings", json=dict(slot, action="book", seat="Q2"))
    if response.status_code != 201:
        raise RuntimeError(f"Expected a free Q2 in the lab. HTTP {response.status_code}.")
    return response.json(), response.headers["x-request-id"]


def release(receipt):
    payload = dict(action="cancel", reference=receipt["reference"], code=receipt["code"])
    response = CLIENT.post("/bookings", json=payload)
    response.raise_for_status()
    return response.headers["x-request-id"]


def conflict(slot):
    before = counters()["errors"]
    response = CLIENT.post("/bookings", json=dict(slot, action="book", seat="Q2"))
    assert response.status_code == 409 and response.json()["alternative"] == "Q4"
    assert counters()["errors"] == before
    return response.headers["x-request-id"]


def baseline():
    slot, before, samples = session(), counters(), []
    result = dict(start=now(), seconds=300)
    start = time.monotonic()
    for tick in range(300):
        time.sleep(max(0, start + tick - time.monotonic()))
        response = CLIENT.get("/seats", params=slot)
        response.raise_for_status()
        samples.append(response.elapsed.total_seconds() * 1000)
        if tick % 15 == 0:
            receipt, _ = reserve(slot)
            try:
                result["last_conflict"] = conflict(slot)
            finally:
                release(receipt)
    time.sleep(max(0, start + 300 - time.monotonic()))
    after = counters()
    result.update(end=now(), searches=after["searches"] - before["searches"],
                  within_300ms=after["fast"] - before["fast"], errors=after["errors"] - before["errors"],
                  mean_ms=round(statistics.mean(samples), 2),
                  p95_ms=round(sorted(samples)[math.ceil(len(samples) * .95) - 1], 2))
    result["sli_percent"] = round(100 * result["within_300ms"] / result["searches"], 2)
    assert result["searches"] == len(samples) and not result["errors"]
    save("baseline", result)


def alerts():
    response = CLIENT.get("http://127.0.0.1:19090/api/v1/alerts").raise_for_status()
    return [alert["state"] for alert in response.json()["data"]["alerts"]
            if alert["labels"]["alertname"] == "StudySeatDatabaseUnavailable"]


def incident():
    slot = session()
    receipt, created = reserve(slot)
    result = dict(booking=created, conflict=conflict(slot), start=now(), failed_searches=0)
    start = time.monotonic()
    try:
        compose("stop", "db")
        while time.monotonic() - start < 85:
            response = CLIENT.get("/seats", params=slot)
            assert response.status_code == 503
            result["failed_searches"] += 1
            result.setdefault("error", response.headers["x-request-id"])
            assert CLIENT.get("/health").status_code == 503
            assert CLIENT.get("/metrics").status_code == 200
            state = alerts()
            if "pending" in state:
                result.setdefault("pending", now())
            if "firing" in state:
                result.update(firing=now(), alert_seconds=round(time.monotonic() - start, 2))
                time.sleep(6)
                break
            time.sleep(1)
    finally:
        compose("start", "db")
        deadline = time.monotonic() + 60
        while CLIENT.get("/health").status_code != 200:
            if time.monotonic() > deadline:
                raise RuntimeError("Lab database did not recover")
            time.sleep(.5)
        assert "Q2, Quiet study, booked" in CLIENT.get("/seats", params=slot).text
        result["cancelled"] = release(receipt)
    replacement, result["rebooked"] = reserve(slot)
    result.update(recovered=now(), recovery_seconds=round(time.monotonic() - start, 2))
    release(replacement)
    for _ in range(35):
        if not alerts():
            result["cleared"] = now()
            break
        time.sleep(1)
    assert "firing" in result and "cleared" in result
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["start", "baseline", "incidents", "stop"])
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    if args.command == "start":
        start_lab()
    elif args.command == "stop":
        compose("down")
    else:
        verify_lab()
        if args.command == "baseline":
            baseline()
        else:
            trials = []
            for index in (1, 2):
                trials.append(incident())
                save(f"incident-{index}", trials[-1])
            print("Mean recovery time in seconds", statistics.mean(t["recovery_seconds"] for t in trials))
