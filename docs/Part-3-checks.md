# Part 3 | Finding a booking in the logs

The local test on 19 December 2026 used two browser sessions, one isolated PostgreSQL schema and a temporary FastAPI process. The main application's bookings were separate. All 35 automated tests passed on two consecutive runs.

## One seat, three requests

Both students selected Q2 for 20 December at 10:00 Istanbul time. The first student confirmed it, the second received an offer for Q4, and the first then cancelled. Each dialog's request ID matched its response header and exactly one log event.

| Action | Level | HTTP | Duration | Request ID |
|---|---|---:|---:|---|
| Booking created | INFO | 201 | 24.255 ms | `18a0dc691c9d43efb48f4f062d855b23` |
| Booking conflict | WARNING | 409 | 22.418 ms | `57c49f0f32c24e6bade5111f9de4a1a2` |
| Booking cancelled | INFO | 200 | 40.826 ms | `cfb218515f1041c794ee0ee474a4fc1d` |
| Readiness check after removal of the test schema | ERROR | 503 | 14.520 ms | `9b8aa798793f4cd193b7b7a0c6091888` |

These are individual request durations. They do not describe average service performance. The final row tested the missing-table failure path. The main application stayed healthy. A separate automated test simulated a lost database connection.

![Q2 conflict with Q4 offered and the matching request ID visible](part-3-conflict.png)

## Reproduce the lookup

From the project directory, search the [four captured events](part-3-events.jsonl) for the ID in the screenshot.

```powershell
$requestId = '57c49f0f32c24e6bade5111f9de4a1a2'
Get-Content -LiteralPath .\docs\part-3-events.jsonl |
    ForEach-Object { $_ | ConvertFrom-Json } |
    Where-Object { $_.request_id -eq $requestId } |
    Format-List
```

The result contains `booking_conflict`, seat Q2, alternative Q4 and HTTP 409. The server is working and has prevented a double booking. A database outage produces an ERROR event with HTTP 503 instead.

For new tests use the [Docker log viewer](../README.md#watch-a-request-in-the-terminal) and the ID from your own dialog. Direct Python launches still write `output/studyseat.jsonl`. Request IDs identify individual HTTP requests. A cancellation generates a new ID. The booking reference and private code belong in the cancellation form only.

## Privacy and repeatability

The browser check searched the captured output for the real test reference and private code. Neither appeared. Automated tests also check rejected cancellation attempts, invalid request bodies, query parameters and sensitive error text. No raw live log file is committed. The four example events above were selected from the isolated test run.
