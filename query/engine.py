"""Turns a StatsQuery into parameterised SQL.

Only fixed text from this file and metrics.py goes into the SQL. Every value a user
supplies is passed separately as a parameter.
"""
from psycopg.rows import dict_row

from query.metrics import DEFAULT_SORT, METRICS, UNSORTABLE
from query.spec import StatsQuery


class BadQuery(ValueError):
    pass


# discipline -> (view, column for the player's side, column for the other side)
_SOURCES = {
    "batting": ("batting_innings", "batting_id", "bowling_id"),
    "bowling": ("bowling_innings", "bowling_id", "batting_id"),
}


def _lookup(conn, table, id_column, name):
    row = conn.execute(f"SELECT {id_column} FROM {table} WHERE name = %s", [name]).fetchone()
    if row is None:
        raise BadQuery(f"Unknown {table[:-1]}: {name!r}")
    return row[0]


def build(conn, query: StatsQuery):
    view, own, other = _SOURCES[query.discipline]
    metrics = METRICS[query.discipline]
    sort_by = query.sort_by or DEFAULT_SORT[query.discipline]
    if sort_by not in metrics or sort_by in UNSORTABLE:
        allowed = ", ".join(sorted(set(metrics) - UNSORTABLE))
        raise BadQuery(f"Cannot sort {query.discipline} by {sort_by!r}. Choose from: {allowed}")

    f = query.filters
    where, params = [], []

    def add(clause, *values):
        where.append(clause)
        params.extend(values)

    if f.season_from is not None:
        add("m.season >= %s", f.season_from)
    if f.season_to is not None:
        add("m.season <= %s", f.season_to)
    if f.team:
        add(f"s.{own} = %s", _lookup(conn, "franchises", "franchise_id", f.team))
    if f.opposition:
        add(f"s.{other} = %s", _lookup(conn, "franchises", "franchise_id", f.opposition))
    if f.ground:
        add("m.ground_id = %s", _lookup(conn, "grounds", "ground_id", f.ground))
    if f.innings:
        add("s.innings_no = %s", f.innings)
    if f.playoffs is not None:
        add("m.stage IS NOT NULL" if f.playoffs else "m.stage IS NULL")
    if f.positions:
        add("s.position = ANY(%s)", f.positions)
    if f.results:
        # A tie settled by super over stays a tie here, not a win.
        decided = "m.result_type IN ('runs', 'wickets')"
        conditions = {
            "won": f"({decided} AND m.winner_id = s.{own})",
            "lost": f"({decided} AND m.winner_id <> s.{own})",
            "tied": "m.result_type = 'tie'",
            "no result": "m.result_type = 'no result'",
        }
        add("(" + " OR ".join(conditions[r] for r in f.results) + ")")

    by_season = query.group_by == "player_season"
    group = "s.player_id, p.name" + (", m.season" if by_season else "")
    columns = ["s.player_id", "p.name AS player"] + (["m.season"] if by_season else [])
    columns += [f"{sql} AS {key}" for key, (sql, _) in metrics.items()]

    having = []
    for key, value in query.minimum.model_dump(exclude_none=True).items():
        having.append(f"{'count(*)' if key == 'innings' else f'sum(s.{key})'} >= %s")
        params.append(value)

    sql = (
        f"SELECT {', '.join(columns)}, count(*) OVER ()::int AS total_rows "
        f"FROM {view} s JOIN matches m USING (match_id) JOIN players p USING (player_id) "
        + (f"WHERE {' AND '.join(where)} " if where else "")
        + f"GROUP BY {group} "
        + (f"HAVING {' AND '.join(having)} " if having else "")
        + f"ORDER BY {sort_by} {query.order.upper()} NULLS LAST, p.name, s.player_id"
        + (", m.season" if by_season else "")
        + " LIMIT %s OFFSET %s"
    )
    return sql, params + [query.limit, query.offset]


def run(conn, query: StatsQuery):
    sql, params = build(conn, query)
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(sql, params).fetchall()
    total = rows[0]["total_rows"] if rows else 0
    for rank, row in enumerate(rows, start=query.offset + 1):
        del row["total_rows"]
        row["rank"] = rank
    return {"total": total, "rows": rows}
