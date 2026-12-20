"""Floor plan, study hours and the rules for suggesting a replacement seat."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

ISTANBUL = ZoneInfo("Europe/Istanbul")
STARTS = range(8, 22, 2)
AREAS = {"Q": "Quiet study", "M": "Main hall", "T": "Shared tables"}
OUTLETS = {
    "Q": {2, 4, 5, 7, 10, 12, 13, 15},
    "M": {1, 4, 5, 8, 9, 12, 13, 16},
    "T": {1, 2, 7, 8, 9, 10, 15, 16},
}


@dataclass(frozen=True)
class Seat:
    code: str
    outlet: bool
    available: bool


def available_dates(now: datetime) -> list[date]:
    """Offer 14 study dates, starting tomorrow if today's last session has started."""
    first = now.date() if remaining_starts(now.date(), now) else now.date() + timedelta(days=1)
    return [first + timedelta(days=i) for i in range(14)]


def remaining_starts(day: date, now: datetime) -> list[int]:
    return [
        hour for hour in STARTS
        if datetime(day.year, day.month, day.day, hour, tzinfo=ISTANBUL) > now
    ]


def alternative(layout: dict[str, list[Seat]], original: str, area: str, power: bool):
    """Respect the filters, preferring a nearby seat in the same section."""
    options = [
        seat.code for key, group in layout.items() for seat in group
        if seat.available and seat.code != original
        and (not area or key == area) and (not power or seat.outlet)
    ]
    return min(options, default=None, key=lambda code: (
        code[0] != original[0], abs(int(code[1:]) - int(original[1:])), code
    ))
