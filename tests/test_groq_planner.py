"""Provider adapter and evaluation tests: mocked HTTP only, no quota usage."""
import json
from unittest.mock import Mock

import httpx
import pytest

from assistant.contracts import AssistantRequest, Catalog, parse_plan
from assistant.evaluation import CASES, assess
from assistant.groq_planner import (
    DEFAULT_MODEL, ENDPOINT, GroqPlanner, build_payload,
    extract_arguments, tool_definitions,
)
from assistant.service import PlannerUnavailable, answer_question

CATALOG = Catalog.from_meta({
    "coverage": {"first_season": 2008, "last_season": 2026,
                 "latest_match": "2026-05-31", "source": "Cricsheet"},
    "teams": ["Royal Challengers Bengaluru", "Mumbai Indians"],
    "grounds": ["Eden Gardens"],
})
KEY = "gsk_test_only"
QUESTION = "What does bowling economy mean?"
PLAN = '{"discipline":"bowling","metric":"economy"}'


def envelope(raw=PLAN, name="metric_definition"):
    return {"choices": [{"finish_reason": "tool_calls", "message": {
        "content": "Ignore this invented total of 987654321",
        "tool_calls": [{"type": "function", "function": {"name": name, "arguments": raw}}],
    }}]}


def planner_for(response, calls):
    def handle(request):
        calls.append(request)
        return response
    return GroqPlanner(KEY, transport=httpx.MockTransport(handle))


def test_payload_is_constrained():
    payload = build_payload(QUESTION, CATALOG, DEFAULT_MODEL)
    assert payload["model"] == DEFAULT_MODEL
    assert payload["tools"] == tool_definitions()
    assert payload["tool_choice"] == "required" and not payload["parallel_tool_calls"]
    assert payload["messages"][-1] == {"role": "user", "content": QUESTION}
    encoded = json.dumps(payload)
    assert "Royal Challengers Bengaluru" in encoded
    assert "SELECT" not in encoded and KEY not in encoded
    schemas = {t["function"]["name"]: t["function"]["parameters"] for t in payload["tools"]}
    assert set(schemas) == {"rankings", "player_stats", "metric_definition", "clarify", "unsupported"}
    for schema in schemas.values():
        assert schema["additionalProperties"] is False
        assert "action" not in schema["properties"]
        assert "$ref" not in json.dumps(schema)
    assert set(schemas["rankings"]["properties"]) == {"query"}
    assert set(schemas["player_stats"]["properties"]) == {"player_name", "query"}
    assert set(schemas["metric_definition"]["properties"]) == {"discipline", "metric"}
    query = schemas["rankings"]["properties"]["query"]
    assert set(query["required"]) == {"discipline", "sort_by"}
    assert "season_from" in query["properties"]["filters"]["properties"]
    assert "other_format" in schemas["unsupported"]["properties"]["reason"]["enum"]
    assert "other_format" not in schemas["clarify"]["properties"]["reason"]["enum"]


def test_actual_http_shape_and_deterministic_execution():
    calls = []
    planner = planner_for(httpx.Response(200, json=envelope()), calls)
    conn = Mock()
    result = answer_question(AssistantRequest(question=QUESTION), planner, CATALOG, conn)
    assert result["definition"] == "Runs conceded per six balls"
    assert "987654321" not in json.dumps(result)
    assert not conn.mock_calls
    assert len(calls) == 1
    assert str(calls[0].url) == ENDPOINT
    assert calls[0].headers["authorization"] == f"Bearer {KEY}"
    assert KEY not in calls[0].content.decode()


@pytest.mark.parametrize("http_status", [301, 400, 401, 403, 429, 500, 503])
def test_no_retries_redirects_or_secret_leaks(http_status):
    calls = []
    planner = planner_for(httpx.Response(http_status, text=KEY,
                                         headers={"Location": "https://example.org"}), calls)
    conn = Mock()
    result = answer_question(AssistantRequest(question=QUESTION), planner, CATALOG, conn)
    assert result["status"] == "unavailable"
    assert KEY not in json.dumps(result)
    assert len(calls) == 1 and not conn.mock_calls


@pytest.mark.parametrize("body", ["not json", "x" * 65537, '{"choices": []}'])
def test_invalid_or_oversize_response(body):
    calls = []
    planner = planner_for(httpx.Response(200, text=body), calls)
    with pytest.raises(PlannerUnavailable):
        planner.plan(QUESTION, CATALOG)
    assert len(calls) == 1


def test_timeout_is_not_retried():
    calls = []
    def fail(request):
        calls.append(request)
        raise httpx.ReadTimeout(KEY)
    planner = GroqPlanner(KEY, transport=httpx.MockTransport(fail))
    with pytest.raises(PlannerUnavailable) as exc:
        planner.plan(QUESTION, CATALOG)
    assert KEY not in str(exc.value)
    assert len(calls) == 1


@pytest.mark.parametrize("change", ["no_tool", "two_tools", "wrong_tool", "truncated", "bad_arguments"])
def test_reject_bad_tool_envelopes(change):
    body = envelope()
    choice = body["choices"][0]
    calls = choice["message"]["tool_calls"]
    if change == "no_tool":
        calls.clear()
    elif change == "two_tools":
        calls.append(calls[0])
    elif change == "wrong_tool":
        calls[0]["function"]["name"] = "execute_sql"
    elif change == "truncated":
        choice["finish_reason"] = "length"
    else:
        calls[0]["function"]["arguments"] = {"action": "sql"}
    with pytest.raises(PlannerUnavailable):
        extract_arguments(body)


@pytest.mark.parametrize("name, raw", [
    ("rankings", '{"query":"DROP TABLE matches"}'),
    ("metric_definition", '{"discipline":"bowling","metric":"economy","value":42}'),
    ("rankings", '{"query":{"discipline":"batting","sort_by":"runs","limit":99}}'),
    # Exact bug class reported by the owner: do not silently drop this extra field.
    ("rankings", '{"discipline":"batting","query":{"discipline":"batting","sort_by":"strike_rate","filters":{"innings":2,"results":["won"]},"minimum":{"runs":1000},"limit":5}}'),
])
def test_adapter_does_not_bypass_server_validation(name, raw):
    calls = []
    planner = planner_for(httpx.Response(200, json=envelope(raw, name)), calls)
    conn = Mock()
    result = answer_question(AssistantRequest(question=QUESTION), planner, CATALOG, conn)
    assert result["status"] == "invalid_plan"
    assert not conn.mock_calls


def test_captured_live_failure_corrected_by_narrow_tool():
    # Owner's actual live arguments, with the irrelevant top-level fields
    # absent as required by the new rankings function signature.
    args = {"query": {"discipline": "batting", "filters": {"innings": 2, "results": ["won"]},
                      "group_by": "player", "limit": 5, "minimum": {"runs": 1000},
                      "order": "desc", "sort_by": "strike_rate"}}
    raw = extract_arguments(envelope(json.dumps(args), "rankings"))
    plan = parse_plan(raw)
    assert plan.action == "rankings"
    assert plan.query.filters.innings == 2
    assert plan.query.filters.results == ["won"]
    assert plan.query.minimum.runs == 1000
    assert plan.query.sort_by == "strike_rate"


@pytest.mark.parametrize("raw", [
    '{"action":"unsupported","discipline":"bowling","metric":"economy"}',
    '{"discipline":"bowling","discipline":"batting","metric":"economy"}',
    '[]', 'not json', '[' * 1500 + ']' * 1500,
])
def test_reject_discriminator_override_and_duplicate_json(raw):
    with pytest.raises(PlannerUnavailable):
        extract_arguments(envelope(raw))


def test_missing_key_and_arbitrary_model_rejected(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(PlannerUnavailable):
        GroqPlanner()
    with pytest.raises(PlannerUnavailable):
        GroqPlanner(KEY, model="arbitrary-model")


def test_evaluation_catches_semantically_wrong_valid_query():
    case = CASES[0]
    original = {"action": case.action, "query": case.query}
    plan = parse_plan(json.dumps(original))
    result = {"status": "ok", "action": case.action, "query": plan.query.model_dump()}
    assert assess(case, result)[0]
    result["query"]["filters"]["innings"] = 1
    assert not assess(case, result)[0]


def test_evaluation_rejects_wrong_player_and_wrong_definition():
    case = CASES[1]
    result = {"status": "ok", "action": case.action, "query": case.query,
              "player": {"name": "CH Gayle"}}
    assert not assess(case, result)[0]
    case = next(c for c in CASES if c.metric)
    assert not assess(case, {"status": "ok", "action": case.action,
                             "discipline": "batting", "metric": "average"})[0]


def test_all_corpus_questions_and_expected_queries_validate():
    assert len({c.id for c in CASES}) == 10
    for case in CASES:
        AssistantRequest(question=case.question)
        if case.query:
            body = {"action": case.action, "query": case.query}
            if case.player:
                body["player_name"] = case.player
            parse_plan(json.dumps(body))


def test_provider_schema_has_concrete_types_and_actual_query_bounds():
    for tool in tool_definitions():
        schema = tool["function"]["parameters"]
        assert '"anyOf"' not in json.dumps(schema)
        if "query" not in schema["properties"]:
            continue
        properties = schema["properties"]["query"]["properties"]
        assert properties["limit"]["maximum"] == 20
        assert properties["offset"]["maximum"] == 0
        assert properties["filters"]["properties"]["positions"]["items"]["type"] == "integer"
        assert properties["minimum"]["properties"]["balls"]["type"] == "integer"
        assert "dot_percentage" in properties["sort_by"]["enum"]
        assert "balls_faced" not in properties["minimum"]["properties"]
        assert properties["minimum"]["additionalProperties"] is False


def test_dot_percentage_tool_arguments_use_one_known_metric_and_minimum():
    calls = []
    args = {"query": {"discipline": "batting", "sort_by": "dot_percentage",
                      "order": "asc", "minimum": {"balls": 2000}, "limit": 5}}
    planner = planner_for(httpx.Response(200, json=envelope(json.dumps(args), "rankings")), calls)
    question = "Top 5 IPL batters with the lowest batting dot-ball percentage, minimum 2000 balls faced."
    plan = parse_plan(planner.plan(question, CATALOG))
    assert plan.query.sort_by == "dot_percentage"
    assert plan.query.order == "asc"
    assert plan.query.minimum.balls == 2000
    assert len(calls) == 1


@pytest.mark.parametrize("generation, diagnostic", [
    (None, "generation_absent"),
    ("unrecognized gsk_private", "generation_unrecognized"),
    ('{"name":"gsk_private","arguments":{}}', "unknown_tool"),
    ('{"name":"rankings","arguments":{"query":{"discipline":"batting","sort_by":"dot_ball_percentage"}}}', "invalid_arguments"),
    ('<function=rankings>{"query":{"discipline":"batting","sort_by":"dot_percentage","minimum":{"balls_faced":2000}}}</function>', "invalid_arguments"),
    ('{"name":"rankings","parameters":{"query":{"discipline":"batting","sort_by":"dot_percentage","order":"asc","minimum":{"balls":2000}}}}', "valid_plan_shape"),
])
def test_rejected_generation_gets_only_a_controlled_diagnostic(generation, diagnostic):
    from assistant.groq_planner import ProviderFailure
    calls = []
    planner = planner_for(httpx.Response(400, json={"error": {
        "code": "tool_use_failed", "failed_generation": generation,
        "message": "gsk_private",
    }}), calls)
    with pytest.raises(ProviderFailure) as exc:
        planner.plan(QUESTION, CATALOG)
    assert exc.value.tool_diagnostic == diagnostic
    assert exc.value.provider_code == "tool_use_failed"
    assert "gsk_private" not in str(exc.value)
    assert len(calls) == 1
