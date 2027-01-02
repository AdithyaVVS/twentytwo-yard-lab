"""Durable sliding-window allowance for actual provider attempts.

No question text, IP address, player names or provider credentials are stored.
Every attempted model call is charged before sending, even on failure.
Separate writer DSN in production; statistics connections remain read-only.
"""
from dataclasses import dataclass
from datetime import timedelta
from math import ceil
from uuid import uuid4

import psycopg
from psycopg import sql

# Deliberately below the owner's Groq free-plan limits of 10 RPM / 100 RPD.
DEFAULT_PER_MINUTE = 2
DEFAULT_PER_DAY = 40
MAX_PER_MINUTE = 2
MAX_PER_DAY = 60
TABLE = sql.Identifier("assistant_control", "provider_attempts")
LOCK_ID = 22112432027


@dataclass(frozen=True)
class Reservation:
    allowed: bool
    retry_after: int = 0


def _reserve_in_transaction(conn, per_minute, per_day, table=TABLE):
    # Serialize read/check/insert across processes. Lock releases on commit
    # or rollback, before ANY provider network activity.
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
    now = conn.execute("SELECT clock_timestamp()").fetchone()[0]
    minute = now - timedelta(minutes=1)
    day = now - timedelta(days=1)
    conn.execute(sql.SQL("DELETE FROM {} WHERE attempted_at <= %s").format(table), (day,))
    count_day, count_minute = conn.execute(
        sql.SQL("""SELECT count(*), count(*) FILTER (WHERE attempted_at > %s)
                   FROM {}""").format(table), (minute,)
    ).fetchone()
    retry = 0
    if count_day >= per_day:
        # If configuration was lowered, wait for enough reservations to expire.
        t = conn.execute(sql.SQL("SELECT attempted_at FROM {} ORDER BY attempted_at LIMIT 1 OFFSET %s").format(table),
                         (count_day - per_day,)).fetchone()[0]
        retry = max(retry, ceil((t + timedelta(days=1) - now).total_seconds()))
    if count_minute >= per_minute:
        t = conn.execute(sql.SQL("SELECT attempted_at FROM {} WHERE attempted_at > %s ORDER BY attempted_at LIMIT 1 OFFSET %s").format(table),
                         (minute, count_minute - per_minute)).fetchone()[0]
        retry = max(retry, ceil((t + timedelta(minutes=1) - now).total_seconds()))
    if retry:
        return Reservation(False, max(1, retry))
    conn.execute(sql.SQL("INSERT INTO {} (attempt_id, attempted_at) VALUES (%s, %s)").format(table),
                 (uuid4(), now))
    return Reservation(True)


class PostgresQuota:
    def __init__(self, url, per_minute=DEFAULT_PER_MINUTE, per_day=DEFAULT_PER_DAY):
        if not 1 <= per_minute <= MAX_PER_MINUTE or not 1 <= per_day <= MAX_PER_DAY:
            raise ValueError("Assistant quota must stay within configured safety ceilings")
        self.url = url
        self.per_minute = per_minute
        self.per_day = per_day

    def reserve(self):
        # A committed transaction is required before contacting Groq. No retries.
        with psycopg.connect(self.url, connect_timeout=5,
                             options="-c statement_timeout=3000 -c lock_timeout=1500") as conn:
            conn.read_only = False
            return _reserve_in_transaction(conn, self.per_minute, self.per_day)
