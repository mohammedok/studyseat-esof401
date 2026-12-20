"""Write one JSON event per application request, using only approved fields."""

import json
import logging
import sys
from datetime import date, datetime, timezone
from uuid import uuid4

from fastapi import Request, Response

logger = logging.getLogger("studyseat.requests")
logger.setLevel(logging.INFO)
logger.propagate = False
if not logger.handlers:
    logger.addHandler(logging.StreamHandler(sys.stdout))


def session_details(request: Request, day: date, start: int, seat: str | None = None):
    """Use validated session fields. A cancellation's seat comes from PostgreSQL."""
    request.state.day = day.isoformat()
    request.state.start_hour = start
    request.state.seat = seat


def log_request(request: Request, response: Response, elapsed: float):
    status = response.status_code
    level = logging.ERROR if status >= 500 else logging.WARNING if status >= 400 else logging.INFO
    request_id = uuid4().hex
    response.headers["X-Request-ID"] = request_id
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "level": logging.getLevelName(level),
        "method": request.method,
        "route": request.url.path,
        "action": getattr(request.state, "action", "request_rejected"),
        "status": status,
        "duration_ms": round(elapsed * 1000, 3),
        "request_id": request_id,
    }
    # Keep the allowlist small. Never serialize request bodies, URLs or exceptions.
    for field in ("seat", "day", "start_hour", "alternative", "error_type"):
        value = getattr(request.state, field, None)
        if value is not None:
            event[field] = value
    logger.log(level, json.dumps(event, separators=(",", ":")))
