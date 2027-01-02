"""Offline planning-boundary tests; no database or AI service is required."""
import json
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from assistant.contracts import AssistantRequest, Catalog, InvalidPlan, parse_plan, plan_schema
from assistant.service import PlannerUnavailable, answer_question, execute_raw_plan

META = {
    "coverage": {"first_season": 2008, "last_season": 2026, "latest_match": "2026-05-31",
                 "source": "Cricsheet", "matches": 1243},
    "teams": ["Royal Challengers Bengaluru", "Mumbai Indians"],
    "grounds": ["Eden Gardens"],
}

@pytest.fixture
def catalog():
    return Catalog.from_meta(META)


def raw_query(**updates):
    query = {"discipline": "batting", "sort_by": "runs", "limit": 10}
    query.update(updates)
    return json.dumps({"action": "rankings", "query": query})


def test_supported_schema_and_question(catalog):
    assert "discriminator" in plan_schema()
    assert AssistantRequest(question="  Top IPL run scorers  ").question == "Top IPL run scorers"
    assert catalog.coverage.last_season == 2026
    assert parse_plan(raw_query()).query.limit == 10


@pytest.mark.parametrize("body", [
    {"question": " "}, {"question": "x" * 501}, {"question": 123},
    {"question": "Top IPL players", "sql": "SELECT 1"},
])
def test_bad_questions(body):
    with pytest.raises(ValidationError):
        AssistantRequest.model_validate(body)


@pytest.mark.parametrize("raw", [
    "not JSON",
    "\x00",
    '{"action":"sql","sql":"SELECT * FROM players"}',
    '{"action":"rankings","query":{"discipline":"batting","sort_by":"runs"},"answer":123}',
    '{"action":"rankings","query":{"discipline":"batting","sort_by":"runs; DROP TABLE matches"}}',
    '{"action":"rankings","query":{"discipline":"batting","sort_by":"wickets"}}',
    '{"action":"rankings","query":{"discipline":"bowling","sort_by":"best"}}',
    '{"action":"rankings","query":{"discipline":"batting","sort_by":"runs","limit":21}}',
    '{"action":"rankings","query":{"discipline":"batting","sort_by":"runs","offset":1}}',
    '{"action":"rankings","query":{"discipline":"batting","sort_by":"runs","limit":"10"}}',
    '{"action":"rankings","query":{"discipline":"batting","sort_by":"runs","filters":{"phase":"death"}}}',
    '{"action":"rankings","query":{"discipline":"bowling","sort_by":"wickets","filters":{"positions":[1]}}}',
    '{"action":"rankings","query":{"discipline":"batting","sort_by":"runs","filters":{"season_from":2026,"season_to":2025}}}',
    '{"action":"player_stats","player_name":"V Kohli","player_id":"invented","query":{"discipline":"batting","sort_by":"runs"}}',
    '{"action":"metric_definition","discipline":"batting","metric":"fictional"}',
    '{"action":"clarify","reason":"invented"}',
    " " * 8193,
])
def test_invalid_model_plans_fail_before_db(raw, catalog):
    with pytest.raises(InvalidPlan):
        parse_plan(raw)
    conn = Mock()
    assert execute_raw_plan(raw, catalog, conn)["status"] == "invalid_plan"
    assert not conn.mock_calls


@pytest.mark.parametrize("raw, status, reason", [
    (raw_query(sort_by="strike_rate"), "clarify", "missing_minimum"),
    (raw_query(sort_by="average", minimum={"innings":0}), "clarify", "missing_minimum"),
    (raw_query(filters={"season_from":2007, "season_to":2026}), "unsupported", "outside_coverage"),
    (raw_query(filters={"team":"RCB"}), "clarify", "unknown_filter"),
    (raw_query(filters={"opposition":"' OR 1=1 --"}), "clarify", "unknown_filter"),
    (raw_query(filters={"ground":"fake"}), "clarify", "unknown_filter"),
    ('{"action":"clarify","reason":"ambiguous_metric"}', "clarify", "ambiguous_metric"),
    ('{"action":"unsupported","reason":"other_format"}', "unsupported", "other_format"),
])
def test_safe_non_query_results_do_not_touch_database(raw, status, reason, catalog):
    conn = Mock()
    result = execute_raw_plan(raw, catalog, conn)
    assert (result["status"], result["reason"]) == (status, reason)
    assert not conn.mock_calls


def test_metric_definition_deterministic(catalog):
    conn = Mock()
    result = execute_raw_plan('{"action":"metric_definition","discipline":"bowling","metric":"economy"}', catalog, conn)
    assert result == {"status":"ok", "action":"metric_definition", "discipline":"bowling",
                      "metric":"economy", "definition":"Runs conceded per six balls"}
    assert not conn.mock_calls


def test_planner_protocol_and_provider_failure(catalog):
    request = AssistantRequest(question="What is economy?")
    planner = Mock()
    planner.plan.return_value = '{"action":"metric_definition","discipline":"bowling","metric":"economy"}'
    assert answer_question(request, planner, catalog)["definition"] == "Runs conceded per six balls"
    planner.plan.assert_called_once_with(request.question, catalog)
    planner.plan.side_effect = PlannerUnavailable("internal token and quota details")
    result = answer_question(request, planner, catalog)
    assert result["status"] == "unavailable"
    assert "token" not in result["message"]
