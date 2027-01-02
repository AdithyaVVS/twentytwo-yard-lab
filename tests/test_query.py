"""Three tiny matches with hand-worked answers."""
import copy
import json
import zipfile

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo

import api.main
from pipeline.config import DATABASE_URL
from pipeline.load import load

CSK, MI = "Chennai Super Kings", "Mumbai Indians"


def over(batter, partner, bowler, runs, wicket=False):
    balls = [{"batter": batter, "non_striker": partner, "bowler": bowler,
              "runs": {"batter": r, "extras": 0, "total": r}} for r in runs]
    if wicket:
        balls[-1]["wickets"] = [{"player_out": batter, "kind": "bowled"}]
    return {"over": 0, "deliveries": balls}


def match(date, outcome, first, second, stage=None):
    return {
        "info": {
            "dates": [date], "venue": "Eden Gardens, Kolkata", "overs": 20, "teams": [CSK, MI],
            "players": {CSK: ["A", "B"], MI: ["C", "D"]},
            "registry": {"people": {n: n.lower() for n in "ABCD"}},
            "outcome": outcome, "event": {"stage": stage} if stage else {},
        },
        "innings": [{"team": CSK, "overs": [first]}, {"team": MI, "overs": [second]}],
    }


MATCHES = [
    # A: 10 off 3, out. C chases: 12 off 2, not out. MI win.
    match("2020-04-01", {"winner": MI, "by": {"wickets": 10}},
          over("A", "B", "C", [6, 4, 0], wicket=True), over("C", "D", "A", [6, 6])),
    # A: 6 off 1, not out. C: 0 off 1, out. CSK win the final.
    match("2021-04-01", {"winner": CSK, "by": {"runs": 6}},
          over("A", "B", "C", [6]), over("C", "D", "A", [0], wicket=True), stage="Final"),
    # Abandoned. A: 1 off 1.
    match("2021-04-05", {"result": "no result"},
          over("A", "B", "C", [1]), over("C", "D", "A", [1])),
]


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    test_url = make_conninfo(DATABASE_URL, dbname="ipl_test")
    with psycopg.connect(DATABASE_URL, autocommit=True) as admin:
        if not admin.execute("SELECT 1 FROM pg_database WHERE datname = 'ipl_test'").fetchone():
            admin.execute("CREATE DATABASE ipl_test")
    path = tmp_path_factory.mktemp("data") / "sample.zip"
    with zipfile.ZipFile(path, "w") as archive:
        for number, data in enumerate(MATCHES, start=1):
            archive.writestr(f"{number}.json", json.dumps(copy.deepcopy(data)))
    load(path, test_url)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(api.main, "DATABASE_URL", test_url)
        yield TestClient(api.main.app)


def ask(client, discipline="batting", **body):
    response = client.post("/stats/query", json={"discipline": discipline, **body})
    assert response.status_code == 200, response.text
    return response.json()["rows"]


def player(rows, name):
    return next(r for r in rows if r["player"] == name)


def test_career_figures(client):
    a = player(ask(client), "A")
    assert (a["innings"], a["runs"], a["balls"], a["not_outs"], a["highest"]) == (3, 17, 5, 2, 10)
    assert (a["average"], a["strike_rate"], a["sixes"], a["fours"]) == (17.0, 340.0, 2, 1)
    assert a["non_boundary_strike_rate"] == 50.0      # 1 run off 2 non-boundary balls


def test_successful_chase(client):
    rows = ask(client, filters={"innings": 2, "results": ["won"]})
    assert [(r["player"], r["runs"]) for r in rows if r["balls"]] == [("C", 12)]


@pytest.mark.parametrize("filters, runs", [
    ({"season_from": 2021}, 7),
    ({"season_to": 2020}, 10),
    ({"results": ["won", "lost"]}, 16),
    ({"results": ["no result"]}, 1),
    ({"playoffs": True}, 6),
    ({"team": CSK, "opposition": MI, "ground": "Eden Gardens", "positions": [1]}, 17),
])
def test_filters(client, filters, runs):
    assert player(ask(client, filters=filters), "A")["runs"] == runs


def test_minimum_sort_and_grouping(client):
    assert [r["player"] for r in ask(client, minimum={"runs": 13})] == ["A", "C"]
    assert [r["player"] for r in ask(client, minimum={"runs": 14})] == ["A"]
    top = ask(client, sort_by="strike_rate", limit=1)[0]
    assert (top["player"], top["strike_rate"], top["rank"]) == ("A", 340.0, 1)
    seasons = ask(client, group_by="player_season", filters={"team": CSK}, minimum={"balls": 1})
    assert [(r["season"], r["runs"]) for r in seasons] == [(2020, 10), (2021, 7)]


def test_bowling(client):
    c = player(ask(client, "bowling"), "C")
    assert (c["innings"], c["balls"], c["runs"], c["wickets"], c["best"]) == (3, 5, 17, 1, "1/10")
    assert (c["economy"], c["strike_rate"]) == (20.4, 5.0)


@pytest.mark.parametrize("body", [
    {"discipline": "batting", "sort_by": "runs; DROP TABLE matches"},
    {"discipline": "batting", "filters": {"team": "' OR 1=1 --"}},
    {"discipline": "batting", "minimum": {"wickets": 1}},
    {"discipline": "bowling", "filters": {"positions": [1]}},
    {"discipline": "batting", "filters": {"colour": "red"}},
    {"discipline": "batting", "limit": 100000},
])
def test_bad_requests_are_rejected(client, body):
    assert client.post("/stats/query", json=body).status_code == 422


def test_meta(client):
    data = client.get("/meta").json()
    assert data["teams"] == [CSK, MI]
    assert data["coverage"]["latest_match"] == "2021-04-05"


def test_past_end_page_preserves_total(client):
    first = client.post("/stats/query", json={"discipline": "batting", "limit": 1}).json()
    later = client.post("/stats/query", json={"discipline": "batting", "limit": 1, "offset": 99}).json()
    assert later == {"rows": [], "total": first["total"]}


def test_live_coverage_counts_and_readiness(client):
    response = client.get("/meta")
    assert response.status_code == 200
    coverage = response.json()["coverage"]
    assert coverage["matches"] == 3 and coverage["players"] == 4 and coverage["deliveries"] > 0
    assert client.get("/health/ready").json() == {"status": "ready"}


def test_cached_real_sql_result(client):
    import api.main as api
    from unittest.mock import patch
    api.cache.clear()
    body = {"discipline": "bowling", "minimum": {"balls": 1}}
    first = client.post("/stats/query", json=body)
    assert first.status_code == 200 and first.headers["X-Cache"] == "MISS"
    with patch.object(api.psycopg, "connect", side_effect=RuntimeError("cache opened DB")):
        second = client.post("/stats/query", json=body)
    assert second.status_code == 200 and second.headers["X-Cache"] == "HIT"
    assert first.json() == second.json()
    api.cache.clear()
