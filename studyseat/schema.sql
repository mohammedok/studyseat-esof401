CREATE TABLE IF NOT EXISTS seats (
    code text PRIMARY KEY,
    area text NOT NULL CHECK (area IN ('Q', 'M', 'T')),
    number smallint NOT NULL CHECK (number BETWEEN 1 AND 16),
    outlet boolean NOT NULL,
    CHECK (code = area || number::text),
    UNIQUE (area, number)
);

CREATE TABLE IF NOT EXISTS bookings (
    reference text PRIMARY KEY,
    seat_code text NOT NULL REFERENCES seats(code),
    study_day date NOT NULL,
    start_hour smallint NOT NULL CHECK (start_hour IN (8, 10, 12, 14, 16, 18, 20)),
    cancel_digest bytea NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    cancelled_at timestamptz
);

-- A cancelled booking remains in the history and releases its place in the index.
CREATE UNIQUE INDEX IF NOT EXISTS one_active_booking
    ON bookings (study_day, start_hour, seat_code)
    WHERE cancelled_at IS NULL;
