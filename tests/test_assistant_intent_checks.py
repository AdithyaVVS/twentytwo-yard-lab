"""Narrow semantic guard: valid SQL is not enough if the intent is wrong."""
import json
from unittest.mock import Mock

import pytest

from assistant.contracts import Catalog, AssistantRequest
from assistant.groq_planner import build_payload, DEFAULT_MODEL
from assistant.intent_checks import explicit_team_roles, check_team_intent
from assistant.service import answer_question
from api.assistant_runtime import AssistantRuntime
from assistant.quota import Reservation

CATALOG = Catalog.from_meta({
    "coverage":{"first_season":2008,"last_season":2026,"latest_match":"2026-05-31","source":"Cricsheet"},
    "teams":["Mumbai Indians","Chennai Super Kings","Royal Challengers Bengaluru",
             "Delhi Capitals","Deccan Chargers"],
    "grounds":["Wankhede Stadium"],
})
QUESTION = "Top 5 IPL batters by runs against Mumbai Indians between the 2016 and 2020 seasons, inclusive."


def plan(**filters):
    return json.dumps({"action":"rankings","query":{
        "discipline":"batting","sort_by":"runs","limit":5,"filters":filters}})


@pytest.mark.parametrize("question, expected", [
    (QUESTION, {"opposition":"Mumbai Indians"}),
    ("Top 5 wicket takers for CSK against MI", {"team":"Chennai Super Kings","opposition":"Mumbai Indians"}),
    ("Runs for Royal Challengers Bangalore", {"team":"Royal Challengers Bengaluru"}),
    ("Who scored most while representing the Mumbai Indians?", {"team":"Mumbai Indians"}),
    ("Top runs against  mUmBaI   iNdIaNs", {"opposition":"Mumbai Indians"}),
    ("Best batter at Wankhede Stadium", {}),
    ("Mumbai Indians vs CSK", {}),
    ("Top runs for DC", {}),  # historical ambiguity, deliberately no hint
    ("Runs against a non-recorded team", {}),
    ("Runs against MII", {}),
])
def test_explicit_franchise_hints(question, expected):
    result = explicit_team_roles(question, CATALOG)
    assert not result.ambiguous and result.filters == expected


@pytest.mark.parametrize("question", [
    "Runs against MI or CSK",
    "Runs for CSK and RCB",
    "Runs for MI against MI",
    "Runs against MI and against CSK",
    "Runs not against MI",
    "Runs for or against Mumbai Indians",
])
def test_multiple_or_negated_franchise_choices_not_silently_selected(question):
    result = explicit_team_roles(question, CATALOG)
    assert result.ambiguous and not result.filters
    rejection = check_team_intent(question, plan(opposition="Mumbai Indians"), CATALOG)
    assert rejection["reason"] == "team_role_ambiguous"


def test_model_receives_explicit_roles_in_structured_hint_and_field_descriptions():
    payload = build_payload(QUESTION, CATALOG, DEFAULT_MODEL)
    metadata = json.loads(payload["messages"][0]["content"].split("Trusted catalog:\n",1)[1])
    assert metadata["explicit_team_role_hints"] == {"opposition":"Mumbai Indians"}
    assert not metadata["team_role_ambiguous"]
    for tool in payload["tools"]:
        props = tool["function"]["parameters"]["properties"]
        if "query" in props:
            fs = props["query"]["properties"]["filters"]["properties"]
            assert "REPRESENTED" in fs["team"]["description"]
            assert "AGAINST" in fs["opposition"]["description"]


def test_captured_wrong_team_is_rejected_not_rewritten():
    wrong = plan(team="Mumbai Indians", season_from=2016, season_to=2020)
    result = check_team_intent(QUESTION, wrong, CATALOG)
    assert result["reason"] == "team_role_mismatch"
    assert result["expected_filters"] == {"opposition":"Mumbai Indians"}
    planner = Mock()
    planner.plan.return_value = wrong
    conn = Mock()
    guarded = answer_question(AssistantRequest(question=QUESTION), planner, CATALOG, conn)
    assert guarded == result and not conn.mock_calls
    assert check_team_intent(QUESTION, plan(opposition="Mumbai Indians",season_from=2016,season_to=2020), CATALOG) is None


def test_both_roles_required_and_unsupported_plan_not_forced():
    q = "Top wicket takers playing for CSK against MI"
    assert check_team_intent(q, plan(opposition="Mumbai Indians"), CATALOG)["reason"] == "team_role_mismatch"
    assert check_team_intent(q, plan(team="Chennai Super Kings",opposition="Mumbai Indians"), CATALOG) is None
    assert check_team_intent(q, '{"action":"unsupported","reason":"unsupported_operation"}', CATALOG) is None
    assert check_team_intent(q, "not json", CATALOG) is None  # strict parser handles invalid plan


def test_conflicting_api_plan_never_executes_or_caches():
    planner, quota, execute = Mock(), Mock(), Mock()
    planner.plan.return_value = plan(team="Mumbai Indians")
    quota.reserve.return_value = Reservation(True)
    runtime = AssistantRuntime(planner, quota)
    request = AssistantRequest(question=QUESTION)
    for _ in range(2):
        reply = runtime.answer(request, lambda: CATALOG, execute)
        assert reply.http_status == 200
        assert reply.body["reason"] == "team_role_mismatch"
        assert reply.headers["X-Cache"] == "BYPASS"
        assert reply.body["presentation"]["context"] == ["Opposition requested: Mumbai Indians"]
        assert "rows" not in reply.body
    assert not execute.called and planner.plan.call_count == 2 and quota.reserve.call_count == 2
