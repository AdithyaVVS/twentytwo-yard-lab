"""Check the loaded database and print leaders to compare with official records.

Usage: python -m pipeline.validate
"""
import sys

import psycopg

from pipeline.config import DATABASE_URL

# Figures from the audit of the 2026-12-31 download. Update after adding new matches.
EXPECTED = {
    "matches": ("SELECT count(*) FROM matches", 1243),
    "deliveries": ("SELECT count(*) FROM deliveries", 295732),
    "super over innings": ("SELECT count(*) FROM innings WHERE is_super_over", 34),
    "franchises": ("SELECT count(*) FROM franchises", 15),
    "grounds": ("SELECT count(*) FROM grounds", 36),
    "players": ("SELECT count(*) FROM players", 809),
    "run-margin mismatches": ("""
        SELECT count(*) FROM matches m
        JOIN innings a ON a.match_id = m.match_id AND a.innings_no = 1
        JOIN innings b ON b.match_id = m.match_id AND b.innings_no = 2
        WHERE m.result_type = 'runs' AND m.method IS NULL AND a.runs - b.runs <> m.margin""", 0),
    "batter runs lost in views": ("""
        SELECT (SELECT sum(d.runs_batter) FROM deliveries d
                JOIN innings i USING (match_id, innings_no) WHERE NOT i.is_super_over)
             - (SELECT sum(runs) FROM batting_innings)""", 0),
}

LEADERS = {
    "Most runs": """
        SELECT p.name, count(*) AS innings, sum(b.runs) AS runs
        FROM batting_innings b JOIN players p USING (player_id)
        GROUP BY p.player_id, p.name ORDER BY runs DESC, p.name LIMIT 5""",
    "Most wickets": """
        SELECT p.name, count(*) AS innings, sum(b.wickets) AS wickets
        FROM bowling_innings b JOIN players p USING (player_id)
        GROUP BY p.player_id, p.name ORDER BY wickets DESC, p.name LIMIT 5""",
}


def main():
    failed = False
    with psycopg.connect(DATABASE_URL) as conn:
        for label, (query, expected) in EXPECTED.items():
            actual = conn.execute(query).fetchone()[0]
            ok = actual == expected
            failed |= not ok
            print(f"{'OK  ' if ok else 'FAIL'} {label}: {actual} (expected {expected})")
        for title, query in LEADERS.items():
            print(f"\n{title} (name, innings, total)")
            for row in conn.execute(query):
                print("  ", *row)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
