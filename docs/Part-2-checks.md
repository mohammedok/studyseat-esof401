# StudySeat Part 2 verification

Local checks on 19 December 2026 used PostgreSQL 17.12, Docker Compose and a Python 3.13 FastAPI server. The test schemas were separate from the student-facing tables. No practice bookings were left on the main map.

## Test results

| Check | Observed result |
|---|---|
| Repeat setup | 48 unique seats, 16 per area, eight outlets per area. Existing reservations survived initialization. |
| Run `python -m pytest -q` twice | 30 tests passed in each run. |
| Submit two concurrent requests for Q2 | One HTTP 201, one HTTP 409, exactly one active booking. The response suggested Q4 without reserving it. |
| Repeat with two browser sessions | The second student could review and then confirm Q4. A third session showed Q4 free before that confirmation. |
| Cancel with the wrong code | Cancellation rejected. Q2 remained reserved. |
| Cancel with the correct code | Q2 became available for rebooking. The first code could not release the new booking. |
| All seats occupied | Seat search returned HTTP 200 and 48 booked seats. Readiness remained healthy. |
| Filter with no alternatives | HTTP 409 returned no replacement outside the requested area or power requirement. |
| Phone and desktop layouts | Tested selection, review and cancellation at narrow widths and checked for horizontal overflow. |

![The second student sees Q4 offered for the same session](booking-conflict.png)

## Database stop and restart

The exercise used an isolated test schema in the project database. A reservation for M16 at 16:00 existed before stopping the database container. The FastAPI process stayed running.

| Check while PostgreSQL was stopped | HTTP status |
|---|---:|
| Readiness | 503 |
| View seats | 503 |
| Submit a booking | 503 |
| Read metrics | 200 |

After starting PostgreSQL again, readiness returned 200. The map still showed M16 booked, a duplicate request returned 409, and the original cancellation details released M16. The test process and temporary schema were removed.

The distinction matters for the demonstration. An occupied library is a valid search result. A database outage means the application cannot determine which seats are free.

## Reproduce the booking conflict

Follow the [two-tab walkthrough](../README.md#try-a-reservation-in-two-tabs). Use another future session if Q2 or Q4 is already taken. A successful receipt contains a private cancellation code. Exclude it from screen recordings and report screenshots. For a repeatable automated check, run `python -m pytest -q tests/test_bookings.py` with the database running.

This local record covers the reservation feature. The final submission will also need a successful hosted pipeline run and personalized monitoring and logging evidence.
