"""Profile and search integration checks against isolated connection-local fixtures.

The TEMP tables shadow the real tables/views in this connection only.
No persistent table is created, modified or dropped by these tests.
"""
import psycopg
import pytest
from fastapi.testclient import TestClient

from api.main import app, connection
from pipeline.config import DATABASE_URL
from query.engine import BadQuery, run
from query.metrics import METRICS
from query.players import profile, search
from query.spec import StatsQuery


@pytest.fixture
def player_conn():
    conn = psycopg.connect(DATABASE_URL)
    try:
        conn.execute("""
            CREATE TEMP TABLE franchises (franchise_id int PRIMARY KEY, name text);
            CREATE TEMP TABLE grounds (ground_id int PRIMARY KEY, name text);
            CREATE TEMP TABLE players (player_id text PRIMARY KEY, name text);
            CREATE TEMP TABLE matches (
                match_id int PRIMARY KEY, season int, ground_id int, stage text,
                result_type text, winner_id int, match_date date DEFAULT CURRENT_DATE
            );
            CREATE TEMP TABLE match_players (
                match_id int, player_id text, franchise_id int, PRIMARY KEY (match_id, player_id)
            );
            CREATE TEMP TABLE batting_innings (
                match_id int, innings_no int, player_id text, batting_id int, bowling_id int,
                position int, runs int, balls int, dots int, fours int, sixes int, is_out boolean
            );
            CREATE TEMP TABLE bowling_innings (
                match_id int, innings_no int, player_id text, batting_id int, bowling_id int,
                balls int, runs int, wickets int, dots int
            );

            INSERT INTO franchises VALUES
                (1, 'Royal Challengers Bengaluru'), (2, 'Mumbai Indians'), (3, 'Delhi Capitals');
            INSERT INTO grounds VALUES (1, 'Ground A'), (2, 'Ground B');
            INSERT INTO players VALUES
                ('kohli-id', 'V Kohli'), ('other-id', 'Other Player'),
                ('harmeet-a', 'Harmeet Singh'), ('harmeet-b', 'Harmeet Singh'),
                ('listed-only', 'Listed Player'), ('orphan', 'No Listed Player');
            INSERT INTO matches VALUES
                (1, 2024, 1, NULL, 'runs', 1), (2, 2025, 2, 'Final', 'wickets', 1),
                (3, 2025, 1, NULL, 'no result', NULL);
            INSERT INTO match_players VALUES
                (1,'kohli-id',1), (2,'kohli-id',1), (3,'kohli-id',1), (1,'other-id',2),
                (1,'harmeet-a',2), (2,'harmeet-b',3), (3,'listed-only',2);
            INSERT INTO batting_innings VALUES
                (1,1,'kohli-id',1,2,1,30,20,5,4,1,false),
                (2,2,'kohli-id',1,3,2,50,25,4,5,2,true),
                (1,2,'other-id',2,1,1,55,25,6,5,3,true),
                (2,1,'harmeet-b',3,1,4,0,1,1,0,0,true);
            INSERT INTO bowling_innings VALUES
                (1,2,'kohli-id',2,1,12,10,0,5),
                (1,1,'other-id',1,2,24,25,2,8);
        """)
        yield conn
    finally:
        conn.rollback()
        conn.close()


def test_search_literal_names_and_initials(player_conn):
    assert search(player_conn, "KOHLI")[0]["player_id"] == "kohli-id"
    record = search(player_conn, "Virat Kohli")[0]
    assert record["player_id"] == "kohli-id"
    assert record["teams"] == ["Royal Challengers Bengaluru"]
    assert record["first_season"] == 2024 and record["last_season"] == 2025
    assert search(player_conn, "%%") == []
    assert search(player_conn, "' OR 1=1 --") == []
    assert search(player_conn, "   ") == []
    assert search(player_conn, "missing-person") == []


def test_search_duplicate_registry_names(player_conn):
    rows = search(player_conn, "Harmeet Singh")
    assert {r["player_id"] for r in rows} == {"harmeet-a", "harmeet-b"}
    assert {tuple(r["teams"]) for r in rows} == {("Mumbai Indians",), ("Delhi Capitals",)}
    assert len(search(player_conn, "Harmeet Singh", 1)) == 1


def test_profile_matches_and_reuses_explorer_metrics(player_conn):
    data = profile(player_conn, "kohli-id")
    assert data["player"]["listed_matches"] == 3
    assert data["player"]["teams"] == ["Royal Challengers Bengaluru"]
    bat = data["batting"]["career"]
    assert (bat["innings"], bat["runs"], bat["not_outs"], bat["average"], bat["strike_rate"]) == (2, 80, 1, 80, 177.78)
    for discipline in ("batting", "bowling"):
        explorer = run(player_conn, StatsQuery(discipline=discipline))["rows"]
        expected = next(r for r in explorer if r["player_id"] == "kohli-id")
        actual = data[discipline]["career"]
        assert {k: actual[k] for k in METRICS[discipline]} == {k: expected[k] for k in METRICS[discipline]}
        for group in ("seasons", "teams", "opposition", "grounds", "innings"):
            rows = data[discipline][group]
            assert all(r["player_id"] == "kohli-id" for r in rows)
            assert sum(r["runs"] for r in rows) == actual["runs"]
            assert sum(r["innings"] for r in rows) == actual["innings"]
    assert [r["season"] for r in data["batting"]["seasons"]] == [2024, 2025]
    assert {r["opposition"] for r in data["batting"]["opposition"]} == {"Mumbai Indians", "Delhi Capitals"}
    assert data["bowling"]["opposition"][0]["opposition"] == "Mumbai Indians"
    assert data["bowling"]["teams"][0]["team"] == "Royal Challengers Bengaluru"
    assert data["bowling"]["innings"][0]["innings_number"] == 2
    assert data["batting"]["innings"][0]["innings_number"] == 1


def test_null_vs_zero_and_unknown_player(player_conn):
    data = profile(player_conn, "kohli-id")
    assert data["bowling"]["career"]["wickets"] == 0
    assert data["bowling"]["career"]["average"] is None
    assert data["bowling"]["career"]["strike_rate"] is None
    listed = profile(player_conn, "listed-only")
    assert listed["player"]["listed_matches"] == 1
    assert listed["batting"]["career"] is None
    assert listed["bowling"]["career"] is None
    assert listed["batting"]["seasons"] == []
    assert listed["player"]["teams"] == ["Mumbai Indians"]
    orphan = profile(player_conn, "orphan")
    assert orphan["player"]["listed_matches"] == 0
    assert orphan["player"]["teams"] == []
    assert profile(player_conn, "not-a-player") is None
    assert profile(player_conn, "' OR 1=1 --") is None


def test_scope_is_internal_and_safe(player_conn):
    q = StatsQuery(discipline="batting")
    assert run(player_conn, q, player_id="' OR 1=1 --")["rows"] == []
    with pytest.raises(BadQuery):
        run(player_conn, q, breakdown="opposition")
    with pytest.raises(BadQuery):
        run(player_conn, q, player_id="kohli-id", breakdown="anything; DROP TABLE players")


def test_player_api(player_conn):
    def override():
        yield player_conn
    app.dependency_overrides[connection] = override
    try:
        with TestClient(app) as client:
            assert client.get("/players/search", params={"q": "V"}).status_code == 422
            assert client.get("/players/search", params={"q": "Kohli", "limit": 21}).status_code == 422
            response = client.get("/players/search", params={"q": "Virat Kohli"})
            assert response.status_code == 200
            assert response.json()["players"][0]["player_id"] == "kohli-id"
            response = client.get("/players/kohli-id")
            assert response.status_code == 200
            assert response.json()["batting"]["career"]["runs"] == 80
            assert response.json()["metrics"]["batting"]["average"] == METRICS["batting"]["average"][1]
            assert client.get("/players/unknown").status_code == 404
    finally:
        app.dependency_overrides.pop(connection, None)
