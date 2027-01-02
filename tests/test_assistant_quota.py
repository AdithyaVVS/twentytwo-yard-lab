"""Actual PostgreSQL sliding-window tests using isolated TEMP tables."""
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict
import pytest

from assistant.quota import PostgresQuota, _reserve_in_transaction
from pipeline.config import DATABASE_URL


@pytest.fixture
def ledger():
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("CREATE TEMP TABLE provider_attempts (attempt_id uuid PRIMARY KEY, attempted_at timestamptz NOT NULL)")
        yield conn, sql.Identifier("pg_temp", "provider_attempts")


def test_exact_rolling_minute_and_day_with_expiry(ledger):
    conn, table = ledger
    assert _reserve_in_transaction(conn, 2, 3, table).allowed
    assert _reserve_in_transaction(conn, 2, 3, table).allowed
    blocked = _reserve_in_transaction(conn, 2, 3, table)
    assert not blocked.allowed and 1 <= blocked.retry_after <= 60
    conn.execute("UPDATE pg_temp.provider_attempts SET attempted_at = clock_timestamp() - interval '61 seconds'")
    assert _reserve_in_transaction(conn, 2, 3, table).allowed
    blocked = _reserve_in_transaction(conn, 2, 3, table)
    assert not blocked.allowed and 86000 < blocked.retry_after <= 86400
    conn.execute("UPDATE pg_temp.provider_attempts SET attempted_at = clock_timestamp() - interval '25 hours'")
    assert _reserve_in_transaction(conn, 2, 3, table).allowed
    assert conn.execute("SELECT count(*) FROM pg_temp.provider_attempts").fetchone()[0] == 1


def test_lowering_limit_waits_for_enough_expirations(ledger):
    conn, table = ledger
    for offset in (50, 40, 10):
        conn.execute("INSERT INTO pg_temp.provider_attempts VALUES (%s, clock_timestamp() - make_interval(secs => %s))",
                     (uuid4(), offset))
    result = _reserve_in_transaction(conn, 1, 60, table)
    assert not result.allowed and 48 <= result.retry_after <= 50


@pytest.mark.parametrize("minute, day", [(0, 40), (3, 40), (2, 0), (2, 61)])
def test_safety_ceiling(minute, day):
    with pytest.raises(ValueError):
        PostgresQuota("not-used", minute, day)


def test_concurrent_reservations_are_durable_across_connections():
    # This test creates a unique, non-project schema; never run it on a nonlocal DB.
    parts = conninfo_to_dict(DATABASE_URL)
    if parts.get("host") not in {"localhost", "127.0.0.1", "::1"}:
        pytest.skip("isolated multi-session test requires local PostgreSQL")
    schema = "test_yardlab_quota_" + uuid4().hex
    table = sql.Identifier(schema, "provider_attempts")
    with psycopg.connect(DATABASE_URL, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            admin.execute(sql.SQL("CREATE TABLE {} (attempt_id uuid PRIMARY KEY, attempted_at timestamptz NOT NULL)").format(table))
            def reserve():
                with psycopg.connect(DATABASE_URL, options="-c statement_timeout=5000") as conn:
                    return _reserve_in_transaction(conn, 2, 40, table).allowed
            with ThreadPoolExecutor(max_workers=5) as pool:
                results = list(pool.map(lambda _: reserve(), range(5)))
            assert sum(results) == 2
            assert admin.execute(sql.SQL("SELECT count(*) FROM {}").format(table)).fetchone()[0] == 2
            # A completely new connection still sees the consumed allowance.
            assert not reserve()
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
