"""Check the student page, metrics, dashboards and request delivery to Loki."""

import os
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def url(name, default):
    return "http://127.0.0.1:" + os.getenv(name + "_PORT", str(default))


def wait_for(check, name, timeout=120):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if check():
                print(name, "OK")
                return
        except (httpx.HTTPError, ValueError, KeyError):
            pass
        time.sleep(2)
    raise RuntimeError(f"{name} failed. Check docker compose ps and service logs.")


def verify():
    app = url("APP", 8000)
    prom = url("PROMETHEUS", 9090)
    grafana = url("GRAFANA", 3000)
    loki = url("LOKI", 3100)
    with httpx.Client(timeout=8, trust_env=False) as client:
        wait_for(lambda: client.get(app + "/health").json().get("status") == "ready", "Database")
        wait_for(lambda: client.get(loki + "/ready").is_success, "Loki")
        page = client.get(app + "/seats").raise_for_status()
        assert page.text.count('data-code="') == 48
        request_id = page.headers["x-request-id"]
        print("Seat search", request_id)

        def scraped():
            targets = client.get(prom + "/api/v1/targets").json()["data"]["activeTargets"]
            return any(t["scrapeUrl"] == "http://app:8000/metrics" and t["health"] == "up" for t in targets)

        def logged():
            query = '{service_name="studyseat"} |= "' + request_id + '"'
            data = client.get(loki + "/loki/api/v1/query_range", params={"query": query}).json()
            return any(request_id in line for stream in data["data"]["result"] for _, line in stream["values"])

        wait_for(scraped, "Prometheus target")
        for uid in ("studyseat-health", "studyseat-logs"):
            endpoint = grafana + "/api/dashboards/uid/" + uid
            wait_for(lambda: bool(client.get(endpoint).json()["dashboard"]["panels"]), uid)
        wait_for(logged, "Matching request ID in Loki via Alloy")


if __name__ == "__main__":
    verify()
