"""Schedule, layout and HTTP checks for the seat finder."""

from datetime import date, datetime, timedelta

import pytest

from conftest import get
from studyseat import database
from studyseat.library import ISTANBUL, available_dates, remaining_starts


def test_library_layout(db):
    database.initialize()
    with database.connect() as conn:
        layout = database.seat_map(conn, date(2027, 1, 10), 10)
    assert list(layout) == ["Q", "M", "T"]
    assert all(len(seats) == 16 for seats in layout.values())
    assert len({seat.code for seats in layout.values() for seat in seats}) == 48
    assert all(sum(seat.outlet for seat in seats) == 8 for seats in layout.values())


def test_no_fabricated_bookings(db):
    with database.connect() as conn:
        layout = database.seat_map(conn, date(2027, 2, 4), 8)
    assert all(seat.available for group in layout.values() for seat in group)
    first_row = layout["Q"][:4]
    assert [s.code for s in first_row if s.outlet and s.available] == ["Q2", "Q4"]


def test_session_boundaries():
    now = datetime(2026, 12, 31, 10, tzinfo=ISTANBUL)
    assert remaining_starts(now.date(), now) == [12, 14, 16, 18, 20]
    assert len(available_dates(now)) == 14
    assert available_dates(now)[0] == now.date()
    assert available_dates(now.replace(hour=20))[0] == date(2027, 1, 1)


def test_home_and_floor_plan(db):
    assert get("/").headers["location"] == "/seats"
    page = get("/seats")
    assert page.status_code == 200
    assert page.text.count('data-code="') == 48
    assert page.text.count('class="desk"') == 6
    assert "Q1, Quiet study, available" in page.text
    assert "Q2, Quiet study, available, power outlet" in page.text
    assert "window" not in page.text.lower()


def test_preserve_filters_across_requests(db):
    day = datetime.now(ISTANBUL).date() + timedelta(days=1)
    page = get(f"/seats?day={day}&start=12&area=Q&power=true")
    assert page.status_code == 200
    for value in (day, 12, "Q"):
        assert f'value="{value}" selected' in page.text
    assert 'value="true" checked' in page.text
    assert 'class="notice"' not in page.text


def test_unavailable_session_is_explained(db):
    page = get("/seats?day=2000-01-01&start=3")
    assert page.status_code == 200
    assert 'class="notice"' in page.text
    assert "2000-01-01" not in page.text


@pytest.mark.parametrize("query", ["day=invalid", "start=abc"])
def test_invalid_query(query):
    assert get("/seats?" + query).status_code == 422


@pytest.mark.parametrize("asset", ["styles.css", "seats.js", "bookings.js", "icons.svg", "plant.svg", "study.svg", "logo.svg"])
def test_static_asset(asset):
    assert get("/static/" + asset).status_code == 200
