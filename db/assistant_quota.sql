-- Additive operational schema; the statistics loader does not rebuild it.
-- Only timestamps and random request IDs are stored, never questions or keys.
BEGIN;
CREATE SCHEMA IF NOT EXISTS assistant_control;
CREATE TABLE IF NOT EXISTS assistant_control.provider_attempts (
    attempt_id uuid PRIMARY KEY,
    attempted_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS provider_attempts_time
    ON assistant_control.provider_attempts (attempted_at);
REVOKE ALL ON SCHEMA assistant_control FROM PUBLIC;
REVOKE ALL ON TABLE assistant_control.provider_attempts FROM PUBLIC;
COMMIT;
