"""Loads one small hand-made match into a separate ipl_test database."""
import json
import zipfile

import psycopg
import pytest
from psycopg.conninfo import make_conninfo

from pipeline.config import DATABASE_URL
from pipeline.load import load


def ball(batter="A", non_striker="B", bowler="X", runs=0, extras=None, wickets=None, **flags):
    extras = extras or {}
    delivery = {
        "batter": batter, "non_striker": non_striker, "bowler": bowler, "extras": extras,
        "runs": {"batter": runs, "extras": sum(extras.values()),
                 "total": runs + sum(extras.values()), **flags},
    }
    if wickets:
        delivery["wickets"] = [{"player_out": p, "kind": k} for p, k in wickets]
    return delivery


FIRST = [
    ball(runs=4),
    ball(runs=4, non_boundary=True),
    ball(extras={"wides": 2}),
    ball(runs=6, extras={"noballs": 1}),
    ball(extras={"legbyes": 1}),
    ball("B", "A", wickets=[("A", "run out")]),         # non-striker run out
    ball("B", "C", wickets=[("B", "retired hurt")]),    # not a dismissal
    ball("D", "C", wickets=[("D", "bowled")]),
]
MATCH = {
    "info": {
        "dates": ["2020-09-19"], "venue": "Sharjah Cricket Stadium", "overs": 20,
        "teams": ["Kings XI Punjab", "Delhi Daredevils"],
        "players": {"Kings XI Punjab": ["A", "B", "C", "D"], "Delhi Daredevils": ["X"]},
        "registry": {"people": {n: n.lower() for n in "ABCDX"}},
        "outcome": {"result": "tie", "eliminator": "Delhi Daredevils"},
    },
    "innings": [
        {"team": "Kings XI Punjab", "overs": [{"over": 0, "deliveries": FIRST}],
         "penalty_runs": {"post": 5}},
        {"team": "Delhi Daredevils", "super_over": True,
         "overs": [{"over": 0, "deliveries": [ball("X", "X", "A", runs=6)]}]},
    ],
}


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    test_url = make_conninfo(DATABASE_URL, dbname="ipl_test")
    with psycopg.connect(DATABASE_URL, autocommit=True) as admin:
        if not admin.execute("SELECT 1 FROM pg_database WHERE datname = 'ipl_test'").fetchone():
            admin.execute("CREATE DATABASE ipl_test")
    path = tmp_path_factory.mktemp("data") / "sample.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("1.json", json.dumps(MATCH))
    load(path, test_url)
    load(path, test_url)  # loading twice must not duplicate anything
    with psycopg.connect(test_url) as conn:
        yield conn


def one(db, sql):
    return db.execute(sql).fetchone()


def test_innings_totals(db):
    # 4 + 4 + 2 wides + 7 no-ball + 1 leg bye + 5 penalty
    assert one(db, "SELECT runs, wickets, legal_balls FROM innings WHERE innings_no = 1") == (23, 2, 6)


def test_batting(db):
    query = ("SELECT position, runs, balls, fours, sixes, is_out FROM batting_innings "
             "WHERE player_id = '{}'")
    assert one(db, query.format("a")) == (1, 14, 4, 1, 1, True)   # run 4 is not a boundary
    assert one(db, query.format("b")) == (2, 0, 2, 0, 0, False)
    assert one(db, query.format("c"))[:3] == (3, 0, 0)            # never faced
    assert one(db, query.format("d"))[0] == 4


def test_bowling_excludes_leg_byes_penalties_run_outs_and_super_over(db):
    assert one(db, "SELECT balls, runs, wickets, wides, noballs FROM bowling_innings") == (
        6, 17, 1, 2, 1)
    assert one(db, "SELECT count(*) FROM bowling_innings") == (1,)


def test_tie_goes_to_super_over_winner(db):
    assert one(db, """SELECT m.result_type, f.name FROM matches m
                      JOIN franchises f ON f.franchise_id = m.winner_id""") == ("tie", "Delhi Capitals")
    assert one(db, "SELECT count(*) FROM matches") == (1,)
