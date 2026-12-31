"""Load a Cricsheet IPL zip into PostgreSQL, replacing whatever was there.

Usage: python -m pipeline.load <path to ipl_json.zip>
The whole load is one transaction: it either finishes or changes nothing.
"""
import json
import sys
import zipfile
from pathlib import Path

import psycopg

from pipeline.config import DATABASE_URL
from pipeline.normalize import franchise, ground

SQL_DIR = Path(__file__).resolve().parent.parent / "db"
NOT_A_WICKET = {"retired hurt", "retired not out"}


def read_matches(zip_path):
    with zipfile.ZipFile(zip_path) as archive:
        matches = [
            (int(Path(name).stem), json.loads(archive.read(name)))
            for name in archive.namelist() if name.endswith(".json")
        ]
    if not matches:
        raise ValueError(f"No match files in {zip_path}")
    return sorted(matches, key=lambda m: (m[1]["info"]["dates"][0], m[0]))


def build_rows(matches):
    franchises, grounds, players = {}, {}, {}
    rows = {name: [] for name in ("matches", "match_players", "innings", "deliveries", "wickets")}

    def team_id(team):
        return franchises.setdefault(franchise(team), len(franchises) + 1)

    for match_id, data in matches:
        info = data["info"]
        registry = info["registry"]["people"]
        date = info["dates"][0]

        ground_key = ground(info["venue"])
        ground_id = grounds.setdefault(ground_key, len(grounds) + 1)
        team1, team2 = (team_id(t) for t in info["teams"])

        for team, names in info["players"].items():
            for name in names:
                players[registry[name]] = name  # matches are date ordered: latest name wins
                rows["match_players"].append((match_id, registry[name], team_id(team)))

        outcome = info["outcome"]
        by = outcome.get("by", {})
        winner = outcome.get("winner") or outcome.get("eliminator") or outcome.get("bowl_out")
        if "runs" in by:
            result_type, margin = "runs", by["runs"]
        elif "wickets" in by:
            result_type, margin = "wickets", by["wickets"]
        else:
            result_type, margin = outcome.get("result", "other"), None

        shortened = (
            "method" in outcome
            or info.get("overs", 20) != 20
            or any(i.get("target", {}).get("overs", 20) != 20
                   for i in data["innings"] if not i.get("super_over"))
        )
        toss = info.get("toss", {})
        rows["matches"].append((
            match_id, date, int(date[:4]), info.get("event", {}).get("stage"), ground_id,
            info["venue"], team1, team2,
            team_id(toss["winner"]) if "winner" in toss else None, toss.get("decision"),
            result_type, team_id(winner) if winner else None, margin,
            outcome.get("method"), shortened,
        ))

        for innings_no, innings in enumerate(data["innings"], start=1):
            batting = team_id(innings["team"])
            total = sum(innings.get("penalty_runs", {}).values())
            fallen = legal = seq = 0
            for over in innings.get("overs", []):
                for ball in over["deliveries"]:
                    seq += 1
                    runs, extras = ball["runs"], ball.get("extras", {})
                    total += runs["total"]
                    legal += "wides" not in extras and "noballs" not in extras
                    rows["deliveries"].append((
                        match_id, innings_no, seq, over["over"],
                        registry[ball["batter"]], registry[ball["bowler"]],
                        registry[ball["non_striker"]],
                        runs["batter"], runs["extras"], runs["total"],
                        *(extras.get(k, 0)
                          for k in ("wides", "noballs", "byes", "legbyes", "penalty")),
                        bool(runs.get("non_boundary")),
                    ))
                    for wicket_no, wicket in enumerate(ball.get("wickets", []), start=1):
                        fallen += wicket["kind"] not in NOT_A_WICKET
                        rows["wickets"].append((
                            match_id, innings_no, seq, wicket_no,
                            registry[wicket["player_out"]], wicket["kind"],
                            [f["name"] for f in wicket.get("fielders", []) if "name" in f],
                        ))
            rows["innings"].append((
                match_id, innings_no, batting, team1 + team2 - batting,
                bool(innings.get("super_over")), total, fallen, legal,
                innings.get("target", {}).get("runs"),
            ))

    return {
        "franchises": [(i, name) for name, i in franchises.items()],
        "grounds": [(i, *key) for key, i in grounds.items()],
        "players": list(players.items()),
        **rows,
    }


def load(zip_path, database_url=DATABASE_URL):
    rows = build_rows(read_matches(zip_path))  # fail on bad input before touching the database
    with psycopg.connect(database_url) as conn:
        conn.execute((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
        with conn.cursor() as cur:
            # Dictionary order matters: referenced tables come first.
            for table, table_rows in rows.items():
                with cur.copy(f"COPY {table} FROM STDIN") as copy:
                    for row in table_rows:
                        copy.write_row(row)
        conn.execute((SQL_DIR / "views.sql").read_text(encoding="utf-8"))
    return {table: len(table_rows) for table, table_rows in rows.items()}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m pipeline.load <path to ipl_json.zip>")
    print("Loading, this can take a minute...")
    for table, count in load(sys.argv[1]).items():
        print(f"{table:15} {count:>8,}")
    print("Done.")
