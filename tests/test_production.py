"""Production safeguards — no remote service, credentials, or full dataset needed."""
from unittest.mock import patch

import psycopg
from fastapi.testclient import TestClient

import api.main as api
from api.guards import RequestBudget, ResponseCache
from query.spec import StatsQuery


def test_cache_expiry_lru_and_byte_limits():
    t = [0]
    c = ResponseCache(ttl=4, max_entries=2, max_bytes=6, max_item=4, clock=lambda: t[0])
    assert c.put("a", b"aa") and c.put("b", b"bb")
    assert c.get("a") == b"aa"
    assert c.put("c", b"ccc") and c.get("b") is None
    assert c.get("a") == b"aa" and c.bytes == 5
    assert not c.put("large", b"xxxxx")
    t[0] = 4
    assert c.get("a") is None and c.get("c") is None and c.bytes == 0


def test_budget_per_peer_global_and_reset():
    t = [0]
    b = RequestBudget(per_peer=2, total=3, interval=10, max_peers=2, clock=lambda: t[0])
    assert b.allow("one")[0] and b.allow("one")[0]
    assert b.allow("one") == (False, 10)
    assert b.allow("two")[0]
    assert b.allow("three") == (False, 10)
    t[0] = 10
    assert b.allow("three")[0]


def test_budget_peer_memory_bound():
    b = RequestBudget(per_peer=100, total=100, max_peers=1)
    assert b.allow("one")[0] and not b.allow("two")[0]
    assert len(b.peers) == 1


def test_key_canonicalisation():
    a = StatsQuery(discipline="batting", filters={"results": ["won", "lost"], "positions": [2, 1]})
    b = StatsQuery(discipline="batting", sort_by="runs", filters={"positions": [1, 2, 1], "results": ["lost", "won"]})
    assert api.query_key(a) == api.query_key(b)
    assert api.query_key(a) != api.query_key(a.model_copy(update={"offset": 20}))


def test_cache_hits_skip_db_and_preserve_response():
    api.cache.clear()
    with TestClient(api.app) as client, patch.object(api, "run", return_value={"total": 1, "rows": [{"runs": 50}]}) as run, patch.object(api.psycopg, "connect") as connect:
        body = {"discipline": "batting"}
        first = client.post("/stats/query", json=body)
        second = client.post("/stats/query", json={**body, "sort_by": "runs"})
        assert first.status_code == 200 and first.headers["X-Cache"] == "MISS"
        assert second.headers["X-Cache"] == "HIT" and first.json() == second.json()
        assert run.call_count == 1 and connect.call_count == 0
    api.cache.clear()


def test_failed_queries_not_cached_and_errors_sanitized():
    api.cache.clear()
    with TestClient(api.app) as client, patch.object(api, "run", side_effect=psycopg.OperationalError("TOP_SECRET")) as run:
        for _ in range(2):
            response = client.post("/stats/query", json={"discipline": "batting"})
            assert response.status_code == 503 and "TOP_SECRET" not in response.text
            assert "Retry-After" in response.headers
        assert run.call_count == 2


def test_health_liveness_no_db_readiness_failure():
    with TestClient(api.app) as client, patch.object(api.psycopg, "connect", side_effect=psycopg.OperationalError("PRIVATE")) as connect:
        assert client.get("/health/live").json() == {"status": "ok"}
        assert connect.call_count == 0
        result = client.get("/health/ready")
        assert result.status_code == 503 and "PRIVATE" not in result.text


def test_rate_limit_response_and_forwarding_header_ignored():
    b = RequestBudget(per_peer=1, total=20)
    from fastapi import FastAPI
    from api.guards import RequestGuard
    app = FastAPI()
    app.add_middleware(RequestGuard, budget=b)
    @app.get("/meta")
    def meta():
        return {}
    with TestClient(app) as c:
        assert c.get("/meta", headers={"X-Forwarded-For": "1.2.3.4"}).status_code == 200
        response = c.get("/meta", headers={"X-Forwarded-For": "5.6.7.8"})
        assert response.status_code == 429 and int(response.headers["Retry-After"]) >= 1


def test_body_limit_works_for_chunked_upload():
    with TestClient(api.app) as client:
        assert client.post("/stats/query", content=b"x"*17000).status_code == 413
        assert client.post("/stats/query", content=iter([b"x"*9000, b"x"*9000])).status_code == 413


def test_query_validation():
    with TestClient(api.app) as client:
        for filters in [{"season_from": 2026, "season_to": 2008}, {"positions": [0]},
                        {"results": ["won"]*17}, {"team": "x"*161}]:
            assert client.post("/stats/query", json={"discipline": "batting", "filters": filters}).status_code == 422
        assert client.post("/stats/query", json={"discipline": "batting", "offset": 100001}).status_code == 422
