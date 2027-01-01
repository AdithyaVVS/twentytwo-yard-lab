"""HTTP API. Run: uvicorn api.main:app --reload, then open http://127.0.0.1:8000/docs"""
import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query

from pipeline.config import DATABASE_URL
from query.engine import BadQuery, run
from query.metrics import METRICS
from query.players import profile, search
from query.spec import StatsQuery

app = FastAPI(title="The 22 Yard Lab: IPL statistics")


def connection():
    # Read-only, with a time limit, so no request can change data or run for ever.
    with psycopg.connect(DATABASE_URL, options="-c statement_timeout=5000") as conn:
        conn.read_only = True
        yield conn


@app.post("/stats/query")
def stats_query(query: StatsQuery, conn=Depends(connection)):
    try:
        return run(conn, query)
    except BadQuery as error:
        raise HTTPException(422, str(error)) from None


@app.get("/meta")
def meta(conn=Depends(connection)):
    def column(sql):
        return [row[0] for row in conn.execute(sql)]

    first, last, latest = conn.execute(
        "SELECT min(season), max(season), max(match_date) FROM matches").fetchone()
    return {
        "coverage": {"first_season": first, "last_season": last, "latest_match": latest,
                     "source": "Cricsheet"},
        "teams": column("SELECT name FROM franchises ORDER BY name"),
        "grounds": column("SELECT name FROM grounds ORDER BY name"),
        "metrics": {discipline: {key: text for key, (_, text) in metrics.items()}
                    for discipline, metrics in METRICS.items()},
    }


@app.get("/players/search")
def player_search(q: str = Query(min_length=2, max_length=80),
                  limit: int = Query(default=10, ge=1, le=20), conn=Depends(connection)):
    return {"players": search(conn, q, limit)}


@app.get("/players/{player_id}")
def player_profile(player_id: str, conn=Depends(connection)):
    result = profile(conn, player_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Player not found")
    return result
