"""Small PostgreSQL data layer. Each connection context owns one transaction."""

import hashlib
import os
import secrets
from datetime import date
from pathlib import Path

import psycopg
from dotenv import load_dotenv

from .library import AREAS, OUTLETS, Seat

BASE = Path(__file__).resolve().parent
load_dotenv(BASE.parent / ".env")


def connect():
    return psycopg.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "55432")),
        dbname=os.getenv("POSTGRES_DB", "studyseat"),
        user=os.getenv("POSTGRES_USER", "studyseat"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        connect_timeout=3,
    )


def initialize():
    with connect() as conn, conn.cursor() as cur:
        cur.execute((BASE / "schema.sql").read_text(encoding="utf-8"))
        cur.executemany(
            """INSERT INTO seats (code, area, number, outlet) VALUES (%s, %s, %s, %s)
               ON CONFLICT (code) DO NOTHING""",
            [(f"{area}{n}", area, n, n in OUTLETS[area]) for area in AREAS for n in range(1, 17)],
        )


def seat_map(conn, day: date, start: int) -> dict[str, list[Seat]]:
    rows = conn.execute(
        """SELECT s.area, s.code, s.outlet, b.reference IS NULL
             FROM seats s LEFT JOIN bookings b
               ON b.seat_code = s.code AND b.study_day = %s
              AND b.start_hour = %s AND b.cancelled_at IS NULL
            ORDER BY s.number""",
        (day, start),
    )
    layout = {area: [] for area in AREAS}
    for area, code, outlet, free in rows:
        layout[area].append(Seat(code, outlet, free))
    return layout


def reserve(conn, seat: str, day: date, start: int) -> tuple[str, str] | None:
    """Let the partial unique index decide which simultaneous request wins."""
    reference = "SS-" + secrets.token_hex(6).upper()
    code = secrets.token_hex(12)
    saved = conn.execute(
        """INSERT INTO bookings (reference, seat_code, study_day, start_hour, cancel_digest)
           VALUES (%s, %s, %s, %s, %s)
           ON CONFLICT (study_day, start_hour, seat_code) WHERE cancelled_at IS NULL
           DO NOTHING RETURNING reference""",
        (reference, seat, day, start, hashlib.sha256(code.encode()).digest()),
    ).fetchone()
    return (reference, code) if saved else None


def cancel(conn, reference: str, code: str):
    """Verify the credentials and release the future seat in one operation."""
    return conn.execute(
        """UPDATE bookings SET cancelled_at = now()
            WHERE reference = %s AND cancel_digest = %s AND cancelled_at IS NULL
              AND study_day + make_time(start_hour, 0, 0) > (now() AT TIME ZONE 'Europe/Istanbul')
            RETURNING seat_code, study_day, start_hour""",
        (reference.strip().upper(), hashlib.sha256(code.strip().lower().encode()).digest()),
    ).fetchone()
