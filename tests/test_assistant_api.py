"""Public API safety and cache tests. No real provider calls or credentials."""
from threading import Event, Thread
from unittest.mock import Mock

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient

import api.main as api
from api.assistant_runtime import AssistantRuntime
from api.guards import RequestBudget, RequestGuard
from assistant.contracts import AssistantRequest, Catalog
from assistant.groq_planner import GroqPlanner, ProviderRateLimited
from assistant.quota import Reservation
from assistant.service import PlannerUnavailable, execute_raw_plan
from query.engine import run
from query.spec import StatsQuery
from test_player_profiles import player_conn  # isolated SQL fixture

META = {
    "coverage": {"first_season": 2008, "last_season": 2026,
                 "latest_match": "2026-05-31", "source": "Cricsheet"},
    "teams": ["Royal Challengers Bengaluru"], "grounds": ["Eden Gardens"],
}
CATALOG = Catalog.from_meta(META)
METRIC = '{"action":"metric_definition","discipline":"bowling","metric":"economy"}'
QUESTION = {"question": "What is bowling economy?"}


@pytest.fixture
def setup(monkeypatch):
    # Each test starts with a fresh HTTP budget window; the real app is shared.
    monkeypatch.setattr(api.assistant_budget, "window", -1)
    clock = [0.0]
    planner = Mock()
    planner.plan.return_value = METRIC
    quota = Mock()
    quota.reserve.return_value = Reservation(True)
    runtime = AssistantRuntime(planner, quota, clock=lambda: clock[0], cache_ttl=10)
    load = Mock(return_value=CATALOG)
    execute = Mock(side_effect=execute_raw_plan)
    monkeypatch.setattr(api, "assistant_runtime", runtime)
    monkeypatch.setattr(api, "load_assistant_catalog", load)
    monkeypatch.setattr(api, "execute_assistant_plan", execute)
    with TestClient(api.app) as client:
        yield client, runtime, planner, quota, load, execute, clock


def test_default_disabled_without_model_or_database(monkeypatch):
    monkeypatch.delenv("AI_ENABLED", raising=False)
    runtime = AssistantRuntime.from_env("secret")
    monkeypatch.setattr(api, "assistant_runtime", runtime)
    mock = Mock()
    monkeypatch.setattr(api, "load_assistant_catalog", mock)
    with TestClient(api.app) as client:
        assert client.get("/assistant/status").json()["enabled"] is False
        result = client.post("/assistant/query", json=QUESTION)
        assert result.status_code == 503
        assert result.json()["status"] == "disabled"
        assert client.get("/health/live").status_code == 200
        assert not mock.mock_calls


@pytest.mark.parametrize("settings", [
    {"AI_ENABLED": "true", "GROQ_API_KEY": ""},
    {"AI_ENABLED": "true", "GROQ_API_KEY": "gsk_test", "AI_GROQ_MODEL": "unsupported-model"},
    {"AI_ENABLED": "true", "GROQ_API_KEY": "gsk_test", "AI_CALLS_PER_DAY": "1000"},
    {"AI_ENABLED": "true", "GROQ_API_KEY": "gsk_test", "APP_ENV": "production"},
    {"AI_ENABLED": "true", "GROQ_API_KEY": "gsk_test", "APP_ENV": "production",
     "AI_QUOTA_DATABASE_URL": "stats_url"},
])
def test_bad_settings_fail_closed(monkeypatch, settings):
    for key in ("AI_ENABLED", "GROQ_API_KEY", "AI_GROQ_MODEL", "AI_CALLS_PER_DAY",
                "AI_CALLS_PER_MINUTE", "AI_QUOTA_DATABASE_URL", "APP_ENV"):
        monkeypatch.delenv(key, raising=False)
    for key, value in settings.items():
        monkeypatch.setenv(key, value)
    assert not AssistantRuntime.from_env("stats_url").enabled


def test_valid_local_configuration_no_network(monkeypatch):
    monkeypatch.setenv("AI_ENABLED", "true")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    for key in ("APP_ENV", "AI_GROQ_MODEL", "AI_CALLS_PER_DAY",
                "AI_CALLS_PER_MINUTE", "AI_QUOTA_DATABASE_URL"):
        monkeypatch.delenv(key, raising=False)
    runtime = AssistantRuntime.from_env("local")
    assert runtime.enabled
    assert runtime.quota.url == "local"
    assert runtime.quota.per_minute == 2 and runtime.quota.per_day == 40


def test_cache_hit_uses_no_provider_quota_or_database(setup):
    client, runtime, planner, quota, load, execute, clock = setup
    assert client.get("/assistant/status").json()["enabled"] is True
    first = client.post("/assistant/query", json=QUESTION)
    second = client.post("/assistant/query", json={"question": "  What is bowling economy?  "})
    assert first.status_code == second.status_code == 200
    assert first.headers["X-Cache"] == "MISS" and second.headers["X-Cache"] == "HIT"
    assert first.json() == second.json()
    assert first.json()["definition"] == "Runs conceded per six balls"
    assert first.json()["presentation"]["identity"] == "The Lab Analyst"
    assert first.json()["presentation"]["takeaway"] == first.json()["definition"]
    assert first.headers["Cache-Control"] == "no-store"
    assert planner.plan.call_count == quota.reserve.call_count == load.call_count == execute.call_count == 1
    clock[0] = 11
    assert client.post("/assistant/query", json=QUESTION).headers["X-Cache"] == "MISS"
    assert planner.plan.call_count == quota.reserve.call_count == 2


def test_cache_available_after_quota_exhaustion(setup):
    client, runtime, planner, quota, load, execute, clock = setup
    assert client.post("/assistant/query", json=QUESTION).status_code == 200
    quota.reserve.return_value = Reservation(False, 88)
    error = client.post("/assistant/query", json={"question": "Top IPL wicket takers"})
    assert error.status_code == 429 and error.headers["Retry-After"] == "88"
    assert error.json()["reason"] == "local_limit"
    assert client.post("/assistant/query", json=QUESTION).headers["X-Cache"] == "HIT"
    assert planner.plan.call_count == execute.call_count == 1
    assert quota.reserve.call_count == 2


def test_quota_database_failure_prevents_provider_call(setup):
    client, _, planner, quota, _, execute, _ = setup
    quota.reserve.side_effect = psycopg.OperationalError("private DSN")
    response = client.post("/assistant/query", json=QUESTION)
    assert response.status_code == 503
    assert response.json()["status"] == "unavailable"
    assert "private DSN" not in response.text
    assert not planner.plan.called and not execute.called
    assert client.get("/health/live").status_code == 200


def test_metadata_failure_never_reserves_quota(setup):
    client, _, planner, quota, load, _, _ = setup
    load.side_effect = psycopg.OperationalError("private DSN")
    assert client.post("/assistant/query", json=QUESTION).status_code == 503
    assert not quota.reserve.called and not planner.plan.called


def test_provider_failure_is_charged_but_not_cached(setup):
    client, _, planner, quota, _, execute, _ = setup
    planner.plan.side_effect = PlannerUnavailable("secret response")
    for _ in range(2):
        response = client.post("/assistant/query", json=QUESTION)
        assert response.status_code == 503 and "secret response" not in response.text
    assert quota.reserve.call_count == planner.plan.call_count == 2
    assert not execute.called


def test_upstream_429_has_cooldown_and_preserves_cached_answers(setup):
    client, _, planner, quota, _, _, clock = setup
    assert client.post("/assistant/query", json=QUESTION).status_code == 200
    planner.plan.side_effect = ProviderRateLimited(80)
    new = {"question": "Who has most IPL wickets?"}
    response = client.post("/assistant/query", json=new)
    assert response.status_code == 429 and response.headers["Retry-After"] == "80"
    assert response.json()["reason"] == "provider_limit"
    clock[0] = 1
    assert client.post("/assistant/query", json=new).headers["Retry-After"] == "79"
    assert client.post("/assistant/query", json=QUESTION).headers["X-Cache"] == "HIT"
    assert planner.plan.call_count == quota.reserve.call_count == 2
    clock[0] = 80
    client.post("/assistant/query", json=new)
    assert planner.plan.call_count == 3


def test_real_adapter_propagates_upstream_retry_after():
    planner = GroqPlanner("gsk_test", transport=httpx.MockTransport(
        lambda _: httpx.Response(429, headers={"Retry-After": "45"}, text="secret")))
    with pytest.raises(ProviderRateLimited) as exc:
        planner.plan(QUESTION["question"], CATALOG)
    assert exc.value.retry_after == 45 and "secret" not in str(exc.value)


def test_bad_model_plan_not_cached_or_executed(setup):
    client, _, planner, quota, _, execute, _ = setup
    planner.plan.return_value = '{"action":"sql","sql":"DROP TABLE matches"}'
    for _ in range(2):
        response = client.post("/assistant/query", json=QUESTION)
        assert response.status_code == 502 and response.json()["status"] == "invalid_plan"
        assert "DROP TABLE" not in response.text
    assert quota.reserve.call_count == 2 and execute.call_count == 2


@pytest.mark.parametrize("body", [{"question": "  "}, {"question": 7},
                                   {"question": "a"*501}, {**QUESTION, "sql": "SELECT 1"}])
def test_invalid_user_input_does_not_consume_quota(setup, body):
    client, _, planner, quota, load, _, _ = setup
    assert client.post("/assistant/query", json=body).status_code == 422
    assert not planner.plan.called and not quota.reserve.called and not load.called


def test_single_inflight_provider_and_slot_release():
    planner = Mock()
    quota = Mock()
    quota.reserve.return_value = Reservation(True)
    entered, release = Event(), Event()
    def plan(*args):
        entered.set()
        assert release.wait(3)
        return METRIC
    planner.plan.side_effect = plan
    runtime = AssistantRuntime(planner, quota)
    request = AssistantRequest(**QUESTION)
    replies = []
    worker = Thread(target=lambda: replies.append(runtime.answer(request, lambda: CATALOG, execute_raw_plan)))
    worker.start()
    try:
        assert entered.wait(2)
        assert runtime.answer(request, lambda: CATALOG, execute_raw_plan).http_status == 503
        assert quota.reserve.call_count == 1
    finally:
        release.set()
        worker.join(3)
    assert not worker.is_alive() and replies[0].http_status == 200
    assert runtime.answer(request, lambda: CATALOG, execute_raw_plan).headers["X-Cache"] == "HIT"


def test_assistant_http_budget_is_independent_from_stats():
    from fastapi import FastAPI
    app = FastAPI()
    app.add_middleware(RequestGuard, budget=RequestBudget(per_peer=1, total=1),
                       assistant_budget=RequestBudget(per_peer=1, total=1))
    @app.get("/assistant/status")
    def status():
        return {}
    @app.get("/meta")
    def meta():
        return {}
    with TestClient(app) as client:
        assert client.get("/assistant/status").status_code == 200
        assert client.get("/assistant/status").status_code == 429
        assert client.get("/meta").status_code == 200
        assert client.get("/meta").status_code == 429


def test_endpoint_returns_actual_query_engine_results(setup, player_conn, monkeypatch):
    client, runtime, planner, quota, load, execute, _ = setup
    from datetime import date
    from assistant.contracts import Coverage
    load.return_value = Catalog(coverage=Coverage(first_season=2024, last_season=2025,
            latest_match=date(2025,5,31)), teams=("Royal Challengers Bengaluru",),
            grounds=("Ground A", "Ground B"))
    query = {"discipline":"batting","sort_by":"strike_rate","filters":{"innings":2,"results":["won"]},
             "minimum":{"runs":30},"limit":5}
    import json
    planner.plan.return_value = json.dumps({"action":"rankings","query":query})
    execute.side_effect = lambda raw, catalog: execute_raw_plan(raw, catalog, player_conn)
    result = client.post("/assistant/query", json={"question":"Fastest successful chasers, minimum 30 runs"})
    assert result.status_code == 200
    expected = run(player_conn, StatsQuery.model_validate(query))
    assert result.json()["rows"] == expected["rows"]
    assert result.json()["total"] == expected["total"] == 1
    assert result.json()["rows"][0]["player"] == "V Kohli"
    assert result.json()["rows"][0]["strike_rate"] == 200
    assert "200.00" in result.json()["presentation"]["takeaway"]


def test_provider_400_only_exposes_allowlisted_machine_code(setup):
    from assistant.groq_planner import GroqPlanner
    client, runtime, _, quota, _, execute, _ = setup
    runtime.planner = GroqPlanner("gsk_test", transport=httpx.MockTransport(lambda _: httpx.Response(
        400, json={"error":{"code":"tool_use_failed", "message":"SECRET", "failed_generation":"PRIVATE_GENERATION"}})))
    response = client.post("/assistant/query", json=QUESTION)
    assert response.status_code == 503
    assert response.json()["reason"] == "provider_http_error"
    assert response.json()["provider_http_status"] == 400
    assert response.json()["provider_code"] == "tool_use_failed"
    assert "SECRET" not in response.text and "PRIVATE_GENERATION" not in response.text
    assert quota.reserve.call_count == 1 and not execute.called


def test_provider_unknown_error_code_not_exposed(setup):
    from assistant.groq_planner import GroqPlanner
    client, runtime, _, _, _, _, _ = setup
    runtime.planner = GroqPlanner("gsk_test", transport=httpx.MockTransport(lambda _: httpx.Response(
        400, json={"error":{"code":"gsk_PRIVATE", "message":"gsk_PRIVATE"}})))
    response = client.post("/assistant/query", json=QUESTION)
    assert response.status_code == 503
    assert response.json()["provider_http_status"] == 400
    assert "provider_code" not in response.json() and "gsk_PRIVATE" not in response.text


def test_provider_bad_envelope_diagnostic(setup):
    from assistant.groq_planner import GroqPlanner
    client, runtime, _, _, _, execute, _ = setup
    runtime.planner = GroqPlanner("gsk_test", transport=httpx.MockTransport(lambda _: httpx.Response(
        200, json={"choices": [{"finish_reason": "stop", "message": {"content": "UNSAFE"}}]})))
    response = client.post("/assistant/query", json=QUESTION)
    assert response.status_code == 503 and response.json()["reason"] == "tool_envelope"
    assert "UNSAFE" not in response.text and not execute.called


def test_rejected_provider_generation_is_never_executed_or_exposed(setup):
    from assistant.groq_planner import GroqPlanner
    client, runtime, _, quota, _, execute, _ = setup
    rejected = '{"name":"rankings","arguments":{"query":{"discipline":"batting","sort_by":"dot_percentage","minimum":{"balls":2000}}}}'
    import json
    runtime.planner = GroqPlanner("gsk_test", transport=httpx.MockTransport(lambda _: httpx.Response(
        400, json={"error": {"code":"tool_use_failed", "message":"PRIVATE_ERROR", "failed_generation":rejected}})))
    response = client.post("/assistant/query", json={"question":"Lowest batting dot percentage with 2000 balls"})
    assert response.status_code == 503
    assert response.json()["tool_diagnostic"] == "valid_plan_shape"
    assert response.json()["provider_code"] == "tool_use_failed"
    assert "PRIVATE_ERROR" not in response.text and "dot_percentage" not in response.text
    assert quota.reserve.call_count == 1 and not execute.called


def test_local_guard_endpoint_needs_no_provider_or_quota(setup):
    client, _, planner, quota, load, execute, _ = setup
    load.return_value = CATALOG.model_copy(update={"player_names": ("V Kohli", "RG Sharma")})
    cases = [
        ("Top IPL run scorers in the 2007 season", "outside_coverage"),
        ("Compare Virat Kohli and Rohit Sharma's full IPL batting careers side by side", "unsupported_operation"),
    ]
    for question, reason in cases:
        response = client.post("/assistant/query", json={"question": question})
        assert response.status_code == 200 and response.json()["reason"] == reason
        assert response.json()["plan_source"] == "local_guard"
    assert not planner.plan.called and not quota.reserve.called and not execute.called
