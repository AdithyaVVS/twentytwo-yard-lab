"""Compare the engine on the real data with the owner's earlier pandas research.

Usage: python -m query.crosscheck
Expected figures: rcb_results/rankings.csv, "Full" rows (RCB 2011-2017, no-results excluded),
downloaded 2026-12-31.
"""
import sys

import psycopg

from pipeline.config import DATABASE_URL
from query.engine import run
from query.spec import StatsQuery

# player: (innings, runs, balls, outs)
EXPECTED = {
    "CH Gayle": (82, 3152, 2062, 72),
    "V Kohli": (101, 3698, 2809, 84),
    "AB de Villiers": (91, 2745, 1727, 69),
}


def main():
    query = StatsQuery(discipline="batting", limit=100, filters={
        "team": "Royal Challengers Bengaluru", "season_from": 2011, "season_to": 2017,
        "results": ["won", "lost", "tied"]})
    with psycopg.connect(DATABASE_URL) as conn:
        rows = {row["player"]: row for row in run(conn, query)["rows"]}
    failed = False
    for player, expected in EXPECTED.items():
        row = rows.get(player)
        actual = row and (row["innings"], row["runs"], row["balls"],
                          row["innings"] - row["not_outs"])
        failed |= actual != expected
        print(f"{'OK  ' if actual == expected else 'FAIL'} {player}: "
              f"innings, runs, balls, outs = {actual} (research: {expected})")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
