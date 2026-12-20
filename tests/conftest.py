"""Keep integration tests in a fresh PostgreSQL schema private to each test."""

import asyncio
from uuid import uuid4

import httpx
import pytest
from psycopg import sql

from studyseat import database
from studyseat.main import app


@pytest.fixture
def db(monkeypatch):
    name = "test_" + uuid4().hex
    identifier = sql.Identifier(name)
    connect = database.connect
    with connect() as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(identifier))
    try:
        # No public fallback. All connections, including FastAPI's, use this schema.
        monkeypatch.setenv("PGOPTIONS", "-c search_path=" + name)
        with database.connect() as conn:
            assert conn.execute("SELECT current_schema()").fetchone()[0] == name
        database.initialize()
        yield
    finally:
        # The outage test temporarily replaces database.connect. Use the original.
        with connect() as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(identifier))


async def request(path, payload=None):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        if payload is None:
            return await client.get(path)
        return await client.post(path, json=payload)


def get(path):
    return asyncio.run(request(path))


def post(payload):
    return asyncio.run(request("/bookings", payload))
