"""Regression guards for named-player identity and local scope decisions."""
import json
from unittest.mock import Mock

import pytest

from assistant.contracts import Catalog, AssistantRequest
from assistant.intent_checks import (explicit_player_subject, explicit_seasons,
                                     explicit_comparison, check_intent, preflight_intent)
from assistant.groq_planner import build_payload, DEFAULT_MODEL
from assistant.service import answer_question, execute_raw_plan
from api.assistant_runtime import AssistantRuntime
from assistant.quota import Reservation
from test_player_profiles import player_conn

META = {
    "coverage": {"first_season":2008,"last_season":2026,"latest_match":"2026-05-31","source":"Cricsheet"},
    "teams": ["Royal Challengers Bengaluru", "Mumbai Indians"],
    "grounds": ["Wankhede Stadium"],
}
NAMES = ["AB de Villiers", "V Kohli", "RG Sharma", "MS Dhoni", "JJ Bumrah",
         "Harmeet Singh", "Harmeet Singh", "PRIVATE_UNRELATED_PLAYER"]
CATALOG = Catalog.from_meta(META, player_names=NAMES)
PEAK = "Show AB de Villiers's five IPL batting seasons with the most runs, ranked highest to lowest."


@pytest.mark.parametrize("question,name", [
    (PEAK, "AB de Villiers"),
    ("Show MS Dhoni’s top 4 batting seasons", "MS Dhoni"),
    ("Show Virat Kohli's batting statistics in IPL 2016.", "V Kohli"),
    ("How did Rohit Sharma bat in IPL 2019?", "RG Sharma"),
    ("Show Harmeet Singh's IPL bowling statistics", "Harmeet Singh"),
    ("Show AB de Villiers's IPL batting against MI", "AB de Villiers"),
    ("Show AB de Villiers's batting against JJ Bumrah", None),
    ("Show AB de Villiers's runs and V Kohli's runs", None),
    ("Compare Virat Kohli and Rohit Sharma's full IPL batting careers side by side.", None),
    ("Rank IPL batting player-seasons by runs", None),
    ("Top batters with more runs than V Kohli", None),
    ("Show an unknown player's IPL figures", None),
])
def test_explicit_subject(question, name):
    assert explicit_player_subject(question, CATALOG) == name


@pytest.mark.parametrize("question,years", [
    ("Top IPL run scorers in the 2007 season.", {2007}),
    ("Top IPL run scorers from 2007 to 2010", {2007,2010}),
    ("Top IPL wicket takers from season 2025 through 2028", {2025,2028}),
    ("IPL 2016 batting", {2016}),
    ("Top IPL batters with a minimum of 2000 balls faced", set()),
    ("IPL batters scoring from 2000 to 3000 runs", set()),
    ("IPL top players in 2016 with at least 2000 runs", {2016}),
    ("IPL batters excluding the 2007 season", set()),
    ("2007 Test season", set()),
])
def test_seasons_not_minimums(question, years):
    assert explicit_seasons(question) == years


@pytest.mark.parametrize("question", [
    "Compare Virat Kohli and Rohit Sharma's full IPL batting careers side by side.",
    "Compare AB de Villiers with MS Dhoni in the IPL.",
    "Compare RG Sharma vs V Kohli in IPL 2016.",
])
def test_two_named_player_comparisons_are_local_unsupported(question):
    assert explicit_comparison(question, CATALOG)
    result = preflight_intent(question, CATALOG)
    assert result["status"] == "unsupported"
    assert result["reason"] == "unsupported_operation"


def test_no_automatic_two_player_comparison_for_unknown_or_other_format():
    assert not explicit_comparison("Compare Virat Kohli and something else in IPL", CATALOG)
    assert not explicit_comparison("Compare Virat Kohli and Rohit Sharma in Tests", CATALOG)
    assert preflight_intent("Show Virat Kohli's IPL 2016 runs", CATALOG) is None


def test_provider_tool_is_scoped_only_for_explicit_single_player_and_roster_is_private():
    payload = build_payload(PEAK, CATALOG, DEFAULT_MODEL)
    tools = {t["function"]["name"]: t["function"]["parameters"] for t in payload["tools"]}
    assert "rankings" not in tools
    assert "metric_definition" in tools and "clarify" in tools and "unsupported" in tools
    assert "player_stats" not in tools
    assert set(tools["bound_player_stats"]["properties"]) == {"query"}
    assert tools["bound_player_stats"]["required"] == ["query"]
    metadata = json.loads(payload["messages"][0]["content"].split("Trusted catalog:\n", 1)[1])
    assert metadata["explicit_player_hint"] == "AB de Villiers"
    assert "player_names" not in metadata
    assert "PRIVATE_UNRELATED_PLAYER" not in json.dumps(payload)
    assert len(build_payload("Top IPL run scorers", CATALOG, DEFAULT_MODEL)["tools"]) == 5


def peak_plan(name="AB de Villiers", **updates):
    query = {"discipline":"batting","group_by":"player_season","sort_by":"runs","limit":5,**updates}
    return json.dumps({"action":"player_stats","player_name":name,"query":query})


@pytest.mark.parametrize("raw", [
    '{"action":"rankings","query":{"discipline":"batting","group_by":"player_season","sort_by":"runs","limit":5,"filters":{"team":"Royal Challengers Bengaluru"}}}',
    peak_plan("V Kohli"),
    peak_plan(filters={"team":"Royal Challengers Bengaluru"}),
])
def test_wrong_player_or_inferred_team_never_executes_or_caches(raw):
    planner, quota, execute = Mock(), Mock(), Mock()
    planner.plan.return_value = raw
    quota.reserve.return_value = Reservation(True)
    rt = AssistantRuntime(planner, quota)
    for _ in range(2):
        reply = rt.answer(AssistantRequest(question=PEAK), lambda: CATALOG, execute)
        assert reply.body["reason"] == "player_intent_mismatch"
        assert reply.body["plan_source"] == "model_guard"
        assert reply.body["presentation"]["context"] == ["Player requested: AB de Villiers"]
        assert reply.headers["X-Cache"] == "BYPASS"
        assert "rows" not in reply.body
    assert not execute.called and quota.reserve.call_count == 2


def test_valid_player_scope_and_genuine_unsupported_allowed():
    assert check_intent(PEAK, peak_plan(), CATALOG) is None
    assert check_intent(PEAK, '{"action":"unsupported","reason":"unsupported_statistic"}', CATALOG) is None
    assert check_intent("Show AB de Villiers's IPL runs for RCB",
                        peak_plan(filters={"team":"Royal Challengers Bengaluru"}), CATALOG) is None


@pytest.mark.parametrize("question,reason", [
    ("Top 5 IPL run scorers in the 2007 season.", "outside_coverage"),
    ("Compare Virat Kohli and Rohit Sharma's full IPL batting careers side by side.", "unsupported_operation"),
])
def test_local_guard_uses_no_provider_quota_or_stat_query(question, reason):
    planner, quota, execute = Mock(), Mock(), Mock()
    rt = AssistantRuntime(planner, quota)
    rt.cooldown_until = rt.clock() + 500
    reply = rt.answer(AssistantRequest(question=question), lambda: CATALOG, execute)
    assert reply.http_status == 200 and reply.body["reason"] == reason
    assert reply.body["plan_source"] == "local_guard"
    assert reply.body["presentation"]["identity"] == "The Lab Analyst"
    assert not planner.called and not quota.reserve.called and not execute.called
    assert answer_question(AssistantRequest(question=question), planner, CATALOG)["reason"] == reason
    assert not planner.plan.called


def test_named_player_season_results_stay_bound_to_registry_id(player_conn):
    raw = peak_plan("V Kohli")
    planner = Mock()
    planner.plan.return_value = raw
    result = answer_question(AssistantRequest(question="Show Virat Kohli's IPL batting seasons"),
                             planner, CATALOG, player_conn)
    assert result["status"] == "ok"
    assert result["player"]["player_id"] == "kohli-id"
    assert {r["player"] for r in result["rows"]} == {"V Kohli"}
    assert {r["season"]: r["runs"] for r in result["rows"]} == {2024:30, 2025:50}


def test_build_assistant_catalog_loads_private_names(player_conn):
    from api.main import build_assistant_catalog
    catalog = build_assistant_catalog(player_conn, META)
    assert "V Kohli" in catalog.player_names and catalog.player_names.count("Harmeet Singh") == 2
    # JSON roundtrip through the private cache preserves all names.
    assert Catalog.model_validate_json(catalog.model_dump_json()) == catalog


@pytest.mark.parametrize("question, discipline, season", [
    ("Show Virat Kohli's batting statistics in IPL 2016.", "batting", 2016),
    ("Show JJ Bumrah's IPL 2020 bowling stats.", "bowling", 2020),
    ("Show MS Dhoni's IPL career batting statistics.", "batting", None),
    ("How did Virat Kohli bat in IPL 2019?", "batting", 2019),
    ("Show AB de Villiers’s batting figures in IPL season 2021.", "batting", 2021),
])
def test_general_local_profile_grammar(question, discipline, season):
    from assistant.intent_checks import simple_player_plan
    from assistant.contracts import parse_plan
    p = parse_plan(simple_player_plan(question, CATALOG))
    assert p.query.discipline == discipline
    assert p.query.filters.season_from == p.query.filters.season_to == season
    assert p.query.group_by == "player"
    assert p.query.sort_by == ("runs" if discipline == "batting" else "wickets")


@pytest.mark.parametrize("question", [
    PEAK,
    "Show Virat Kohli's batting statistics in IPL 2016 against MI.",
    "Show Virat Kohli's batting statistics in IPL 2016 in playoffs only.",
    "Show Virat Kohli's batting statistics in IPL 2016 compared to 2017.",
    "Show Virat Kohli's batting statistics in IPL 2016 and bowling stats.",
    "Show unknown player's batting statistics in IPL 2016.",
    "Show Virat Kohli's batting statistics in IPL 2007.",
    "Show IPL batting statistics.",
])
def test_local_profile_grammar_never_discards_additional_qualifiers(question):
    from assistant.intent_checks import simple_player_plan
    assert simple_player_plan(question, CATALOG) is None


def test_local_player_route_uses_same_registry_filtered_engine_and_cache(player_conn):
    planner, quota = Mock(), Mock()
    rt = AssistantRuntime(planner, quota)
    rt.cooldown_until = rt.clock() + 500
    request = AssistantRequest(question="Show Virat Kohli's batting statistics in IPL 2025.")
    execute = Mock(side_effect=lambda raw, catalog: execute_raw_plan(raw, catalog, player_conn))
    answer = rt.answer(request, lambda: CATALOG, execute)
    assert answer.http_status == 200
    assert answer.body["plan_source"] == "local_query"
    assert answer.body["player"]["player_id"] == "kohli-id"
    assert answer.body["rows"][0]["runs"] == 50
    assert answer.headers["X-Cache"] == "MISS"
    assert rt.answer(request, lambda: CATALOG, execute).headers["X-Cache"] == "HIT"
    assert not planner.plan.called and not quota.reserve.called and execute.call_count == 1


def test_scoped_provider_tool_binds_name_only_on_successful_tool_call():
    import httpx
    from assistant.groq_planner import GroqPlanner
    from assistant.contracts import parse_plan
    body = {"choices":[{"finish_reason":"tool_calls", "message":{"tool_calls":[{
        "type":"function", "function":{"name":"bound_player_stats", "arguments":json.dumps({"query":{
            "discipline":"batting", "group_by":"player_season", "sort_by":"runs", "limit":5}})}
    }]}}]}
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=body)
    planner = GroqPlanner("gsk_test", transport=httpx.MockTransport(handler))
    plan = parse_plan(planner.plan(PEAK, CATALOG))
    assert plan.action == "player_stats" and plan.player_name == "AB de Villiers"
    assert plan.query.group_by == "player_season" and plan.query.limit == 5
    assert len(requests) == 1


@pytest.mark.parametrize("name, arguments", [
    ("bound_player_stats", {"query":{"discipline":"batting","sort_by":"runs"},"player_name":"V Kohli"}),
    ("rankings", {"query":{"discipline":"batting","sort_by":"runs"}}),
    ("player_stats", {"query":{"discipline":"batting","sort_by":"runs"},"player_name":"AB de Villiers"}),
])
def test_scoped_provider_rejects_identity_override_or_unoffered_tool(name, arguments):
    import httpx
    from assistant.groq_planner import GroqPlanner, ProviderFailure
    body = {"choices":[{"finish_reason":"tool_calls", "message":{"tool_calls":[{
        "type":"function", "function":{"name":name, "arguments":json.dumps(arguments)}
    }]}}]}
    planner = GroqPlanner("gsk_test", transport=httpx.MockTransport(lambda _: httpx.Response(200, json=body)))
    with pytest.raises(ProviderFailure):
        planner.plan(PEAK, CATALOG)


def test_rejected_bound_tool_is_diagnostic_only():
    import httpx
    from assistant.groq_planner import GroqPlanner, ProviderFailure
    generated = json.dumps({"name":"bound_player_stats","arguments":{"query":{"discipline":"batting","sort_by":"runs"}}})
    planner = GroqPlanner("gsk_test", transport=httpx.MockTransport(lambda _: httpx.Response(400, json={
        "error":{"code":"tool_use_failed","failed_generation":generated}})))
    with pytest.raises(ProviderFailure) as exc:
        planner.plan(PEAK, CATALOG)
    assert exc.value.tool_diagnostic == "valid_plan_shape"


@pytest.mark.parametrize("question", [
    "Show Virat Kohli's batting statistics in IPL 2025.",
    "Show Virat Kohli's IPL career batting statistics.",
])
def test_local_profile_crosscheck_matches_regular_profile_api(player_conn, question):
    from scripts.evaluate_assistant_api import check_player_response
    from assistant.intent_checks import simple_player_plan
    from query.players import profile
    result = execute_raw_plan(simple_player_plan(question, CATALOG), CATALOG, player_conn)
    client = Mock()
    client.get.return_value.status_code = 200
    client.get.return_value.json.return_value = profile(player_conn, "kohli-id")
    assert check_player_response(client, result)[0]
    result["rows"][0]["runs"] += 1
    assert not check_player_response(client, result)[0]
