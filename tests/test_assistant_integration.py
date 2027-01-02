"""Assistant plans execute the actual existing SQL engine on local TEMP fixtures."""
from datetime import date
import json

import pytest

from assistant.contracts import Catalog, Coverage
from assistant.service import execute_raw_plan
from query.engine import run
from query.spec import StatsQuery
from test_player_profiles import player_conn  # reuse isolated SQL fixture


@pytest.fixture
def catalog():
    return Catalog(
        coverage=Coverage(first_season=2024, last_season=2025, latest_match=date(2025, 5, 31)),
        teams=("Royal Challengers Bengaluru", "Mumbai Indians", "Delhi Capitals"),
        grounds=("Ground A", "Ground B"),
    )


def test_chases_identical_to_existing_engine(player_conn, catalog):
    query = {
        "discipline": "batting", "sort_by": "strike_rate", "order": "desc",
        "filters": {"innings": 2, "results": ["won"]}, "minimum": {"runs": 30}, "limit": 10,
    }
    result = execute_raw_plan(json.dumps({"action":"rankings", "query":query}), catalog, player_conn)
    expected = run(player_conn, StatsQuery.model_validate(query))
    assert result["status"] == "ok"
    assert result["rows"] == expected["rows"]
    assert result["total"] == expected["total"] == 1
    assert result["rows"][0]["player"] == "V Kohli"
    assert result["rows"][0]["runs"] == 50
    assert result["rows"][0]["strike_rate"] == 200.0


def test_bowling_identical_to_existing_engine(player_conn, catalog):
    query = {"discipline": "bowling", "sort_by": "wickets", "limit": 10}
    result = execute_raw_plan(json.dumps({"action":"rankings","query":query}), catalog, player_conn)
    expected = run(player_conn, StatsQuery.model_validate(query))
    assert result["status"] == "ok" and result["rows"] == expected["rows"]
    assert result["rows"][0]["wickets"] == 2


def test_player_name_resolution_and_filtered_statistics(player_conn, catalog):
    query = {"discipline":"batting","sort_by":"runs","filters":{"season_from":2025,"season_to":2025},"limit":10}
    raw = json.dumps({"action":"player_stats","player_name":"Virat Kohli","query":query})
    result = execute_raw_plan(raw, catalog, player_conn)
    assert result["status"] == "ok"
    assert result["player"]["player_id"] == "kohli-id"
    assert result["rows"][0]["runs"] == 50
    assert result["rows"] == run(player_conn, StatsQuery.model_validate(query), player_id="kohli-id")["rows"]


def test_duplicate_player_identity_must_not_be_guessed(player_conn, catalog):
    raw = '{"action":"player_stats","player_name":"Harmeet Singh","query":{"discipline":"batting","sort_by":"runs"}}'
    result = execute_raw_plan(raw, catalog, player_conn)
    assert result["status"] == "clarify" and result["reason"] == "ambiguous_player"
    assert {c["player_id"] for c in result["candidates"]} == {"harmeet-a", "harmeet-b"}
    assert not result["candidates_may_be_truncated"]
    assert "rows" not in result


def test_unknown_player_and_empty_qualification(player_conn, catalog):
    raw = '{"action":"player_stats","player_name":"Unknown Player","query":{"discipline":"batting","sort_by":"runs"}}'
    assert execute_raw_plan(raw, catalog, player_conn)["reason"] == "player_not_found"
    raw = '{"action":"rankings","query":{"discipline":"batting","sort_by":"runs","minimum":{"runs":10000}}}'
    result = execute_raw_plan(raw, catalog, player_conn)
    assert result["status"] == "ok" and result["total"] == 0 and result["rows"] == []


def test_player_season_grouping_and_dataset_provenance(player_conn, catalog):
    query = {"discipline":"batting","sort_by":"runs","group_by":"player_season","limit":20}
    raw = json.dumps({"action":"player_stats","player_name":"V Kohli","query":query})
    result = execute_raw_plan(raw, catalog, player_conn)
    assert result["status"] == "ok"
    assert {r["season"]: r["runs"] for r in result["rows"]} == {2024:30, 2025:50}
    assert result["coverage"]["source"] == "Cricsheet"
    assert result["coverage"]["latest_match"] == "2025-05-31"
