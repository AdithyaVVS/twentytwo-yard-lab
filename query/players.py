"""Player search and profiles, using the same aggregates as the Stats Explorer."""
from psycopg.rows import dict_row

from query.engine import run
from query.metrics import METRICS
from query.spec import StatsQuery


def search(conn, term: str, limit: int = 10):
    """Case-insensitive literal substring, with a first-initial/surname fallback.

    The fallback finds registry names like V Kohli for a search like Virat Kohli.
    It is not an identity claim: distinct registry IDs remain separate results.
    """
    term = " ".join(term.casefold().split())
    if len(term) < 2:
        return []
    words = term.split()
    initial = words[0][0]
    surname = words[-1]
    allow_fallback = len(words) >= 2 and len(surname) >= 2
    sql = """
        WITH candidates AS (
            SELECT p.player_id, p.name,
                CASE
                    WHEN lower(p.name) = %(term)s THEN 0
                    WHEN strpos(lower(p.name), %(term)s) = 1 THEN 1
                    WHEN strpos(lower(p.name), %(term)s) > 0 THEN 2
                    ELSE 3
                END AS priority
            FROM players p
            WHERE strpos(lower(p.name), %(term)s) > 0
              OR (%(fallback)s AND left(lower(p.name), 1) = %(initial)s
                  AND strpos(split_part(lower(trim(p.name)), ' ', -1), %(surname)s) = 1)
            ORDER BY priority, p.name, p.player_id
            LIMIT %(limit)s
        )
        SELECT c.player_id, c.name, min(m.season) AS first_season, max(m.season) AS last_season,
               coalesce(array_agg(DISTINCT f.name ORDER BY f.name) FILTER (WHERE f.name IS NOT NULL), ARRAY[]::text[]) AS teams
        FROM candidates c
        LEFT JOIN match_players mp ON mp.player_id = c.player_id
        LEFT JOIN matches m ON m.match_id = mp.match_id
        LEFT JOIN franchises f ON f.franchise_id = mp.franchise_id
        GROUP BY c.player_id, c.name, c.priority
        ORDER BY c.priority, c.name, c.player_id
    """
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(sql, {"term": term, "fallback": allow_fallback, "initial": initial,
                                 "surname": surname, "limit": limit}).fetchall()


def _query_rows(conn, player_id, discipline, *, group_by="player", breakdown=None):
    query = StatsQuery(discipline=discipline, group_by=group_by, limit=100)
    first = run(conn, query, player_id=player_id, breakdown=breakdown)
    rows = first["rows"]
    # Handle future datasets with many more grounds than the current IPL snapshot.
    while len(rows) < first["total"]:
        page = run(conn, query.model_copy(update={"offset": len(rows)}),
                   player_id=player_id, breakdown=breakdown)
        if not page["rows"]:
            break
        rows.extend(page["rows"])
    return rows


def _discipline(conn, player_id, discipline):
    career = _query_rows(conn, player_id, discipline)
    if not career:
        return {"career": None, "seasons": [], "teams": [], "opposition": [], "grounds": [], "innings": []}
    return {
        "career": career[0],
        "seasons": sorted(_query_rows(conn, player_id, discipline, group_by="player_season"),
                          key=lambda row: row["season"]),
        "teams": _query_rows(conn, player_id, discipline, breakdown="team"),
        "opposition": _query_rows(conn, player_id, discipline, breakdown="opposition"),
        "grounds": _query_rows(conn, player_id, discipline, breakdown="ground"),
        "innings": sorted(_query_rows(conn, player_id, discipline, breakdown="innings"),
                          key=lambda row: row["innings_number"]),
    }


def profile(conn, player_id: str):
    """Return None for unknown registry IDs; missing disciplines are explicit nulls."""
    with conn.cursor(row_factory=dict_row) as cur:
        player = cur.execute("""
            SELECT p.player_id, p.name, count(DISTINCT mp.match_id)::int AS listed_matches,
                   min(m.season) AS first_season, max(m.season) AS last_season,
                   coalesce(array_agg(DISTINCT f.name ORDER BY f.name) FILTER (WHERE f.name IS NOT NULL), ARRAY[]::text[]) AS teams
            FROM players p
            LEFT JOIN match_players mp ON mp.player_id = p.player_id
            LEFT JOIN matches m ON m.match_id = mp.match_id
            LEFT JOIN franchises f ON f.franchise_id = mp.franchise_id
            WHERE p.player_id = %s
            GROUP BY p.player_id, p.name
        """, [player_id]).fetchone()
    if player is None:
        return None
    batting = _discipline(conn, player_id, "batting")
    bowling = _discipline(conn, player_id, "bowling")
    return {"player": player, "batting": batting, "bowling": bowling,
            "metrics": {d: {key: meaning for key, (_, meaning) in metrics.items()}
                        for d, metrics in METRICS.items()}}
