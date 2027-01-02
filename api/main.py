"""HTTP API. Run: uvicorn api.main:app --reload."""
import hashlib
import json
import logging
import os
from threading import BoundedSemaphore

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from api.guards import RequestBudget, RequestGuard, ResponseCache
from api.assistant_runtime import AssistantRuntime
from assistant.contracts import AssistantRequest, Catalog
from assistant.service import execute_raw_plan
from pipeline.config import DATABASE_URL
from query.engine import BadQuery, run
from query.metrics import DEFAULT_SORT, METRICS
from query.players import profile, search
from query.spec import StatsQuery

logger = logging.getLogger(__name__)
app = FastAPI(title="The 22 Yard Lab: IPL statistics")
cache = ResponseCache(ttl=int(os.getenv("CACHE_TTL_SECONDS", "300")))
budget = RequestBudget()
assistant_budget = RequestBudget(per_peer=20, total=60)
app.add_middleware(RequestGuard, budget=budget, assistant_budget=assistant_budget)
assistant_runtime = AssistantRuntime.from_env(DATABASE_URL)
db_slots = BoundedSemaphore(4)


class LazyConnection:
    """One read-only connection per cache miss; no connection for cache hits."""
    def __init__(self, url):
        self.url = url
        self.namespace = hashlib.sha256(url.encode()).hexdigest()
        self.conn = None
        self.acquired = False

    def _open(self):
        if self.conn is None:
            if not db_slots.acquire(blocking=False):
                raise HTTPException(503, "Statistics service is busy. Try again shortly.",
                                    headers={"Retry-After": "5"})
            self.acquired = True
            try:
                self.conn = psycopg.connect(self.url, connect_timeout=5,
                                            options="-c statement_timeout=5000")
                self.conn.read_only = True
            except BaseException:
                self.close()
                raise
        return self.conn

    def execute(self, *args, **kwargs):
        return self._open().execute(*args, **kwargs)

    def cursor(self, *args, **kwargs):
        return self._open().cursor(*args, **kwargs)

    def close(self):
        try:
            if self.conn is not None:
                self.conn.close()
                self.conn = None
        finally:
            if self.acquired:
                self.acquired = False
                db_slots.release()


def connection():
    conn = LazyConnection(DATABASE_URL)
    try:
        yield conn
    finally:
        conn.close()


def cached(conn, kind, key, calculate):
    # An overridden connection (e.g. a test fixture) must never read or write the public cache.
    eligible = isinstance(conn, LazyConnection) and cache.ttl > 0
    cache_key = (conn.namespace, kind, key) if eligible else None
    if eligible:
        found = cache.get(cache_key)
        if found is not None:
            return Response(found, media_type="application/json", headers={"X-Cache": "HIT"})
    value = calculate()
    content = json.dumps(jsonable_encoder(value), ensure_ascii=False,
                         separators=(",", ":"), allow_nan=False).encode("utf-8")
    saved = eligible and cache.put(cache_key, content)
    return Response(content, media_type="application/json",
                    headers={"X-Cache": "MISS" if saved else "BYPASS"})


def query_key(query):
    data = query.model_dump(mode="json", exclude_none=True)
    data["sort_by"] = query.sort_by or DEFAULT_SORT[query.discipline]
    # These filters represent sets. Their order and duplicates do not affect the SQL.
    for name in ("results", "positions"):
        if name in data["filters"]:
            data["filters"][name] = sorted(set(data["filters"][name]))
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


@app.exception_handler(psycopg.Error)
async def database_error(request: Request, error: psycopg.Error):
    # Never return DSNs, SQL or raw driver error messages to visitors.
    logger.warning("Database operation failed: %s", type(error).__name__)
    timeout = isinstance(error, psycopg.errors.QueryCanceled)
    return JSONResponse(status_code=503, content={"detail":
        "The query took too long. Please narrow the filters or try again."
        if timeout else "Statistics are temporarily unavailable. Please try again shortly."},
        headers={"Retry-After": "5", "Cache-Control": "no-store"})


@app.get("/health/live")
def health_live():
    return {"status": "ok"}


@app.get("/health/ready")
def health_ready(conn=Depends(connection)):
    # Never served from cache; verify a populated match table and both views.
    row = conn.execute("SELECT EXISTS (SELECT 1 FROM matches), "
                       "to_regclass('batting_innings') IS NOT NULL, "
                       "to_regclass('bowling_innings') IS NOT NULL").fetchone()
    if not all(row):
        raise HTTPException(503, "Statistics database is not ready.")
    return {"status": "ready"}


@app.post("/stats/query")
def stats_query(query: StatsQuery, conn=Depends(connection)):
    try:
        return cached(conn, "stats", query_key(query), lambda: run(conn, query))
    except BadQuery as error:
        raise HTTPException(422, str(error)) from None


def build_meta(conn):
    def column(sql):
        return [row[0] for row in conn.execute(sql)]

    first, last, latest, matches = conn.execute(
        "SELECT min(season), max(season), max(match_date), count(*) FROM matches").fetchone()
    return {
        "coverage": {"first_season": first, "last_season": last, "latest_match": latest,
                     "source": "Cricsheet", "matches": matches,
                     "players": conn.execute("SELECT count(*) FROM players").fetchone()[0],
                     "deliveries": conn.execute("SELECT count(*) FROM deliveries").fetchone()[0]},
        "teams": column("SELECT name FROM franchises ORDER BY name"),
        "grounds": column("SELECT name FROM grounds ORDER BY name"),
        "metrics": {discipline: {key: text for key, (_, text) in metrics.items()}
                    for discipline, metrics in METRICS.items()},
    }


@app.get("/meta")
def meta(conn=Depends(connection)):
    return cached(conn, "meta", "", lambda: build_meta(conn))


@app.get("/players/search")
def player_search(q: str = Query(min_length=2, max_length=80),
                  limit: int = Query(default=10, ge=1, le=20), conn=Depends(connection)):
    term = " ".join(q.casefold().split())
    return cached(conn, "search", (term, limit), lambda: {"players": search(conn, term, limit)})


@app.get("/players/{player_id}")
def player_profile(player_id: str = Path(min_length=1, max_length=80), conn=Depends(connection)):
    def calculate():
        result = profile(conn, player_id)
        if result is None:
            raise HTTPException(status_code=404, detail="Player not found")
        return result
    return cached(conn, "profile", player_id, calculate)


def build_assistant_catalog(conn, meta=None):
    # Keep registry names local. The planner sees only a recognized subject,
    # never the full roster or registry IDs.
    meta = build_meta(conn) if meta is None else meta
    names = [row[0] for row in conn.execute("SELECT name FROM players ORDER BY name")]
    return Catalog.from_meta(meta, player_names=names)


def load_assistant_catalog():
    conn = LazyConnection(DATABASE_URL)
    try:
        # Reuse trusted regular metadata and cache the private registry catalog.
        key = (conn.namespace, "assistant_catalog", "")
        found = cache.get(key)
        if found is not None:
            return Catalog.model_validate_json(found)
        meta_key = (conn.namespace, "meta", "")
        found = cache.get(meta_key)
        catalog = build_assistant_catalog(conn, json.loads(found) if found is not None else None)
        cache.put(key, catalog.model_dump_json().encode("utf-8"))
        return catalog
    finally:
        conn.close()


def execute_assistant_plan(raw, catalog):
    conn = LazyConnection(DATABASE_URL)
    try:
        return execute_raw_plan(raw, catalog, conn)
    finally:
        conn.close()


@app.get("/assistant/status")
def assistant_status():
    return JSONResponse(assistant_runtime.status(), headers={"Cache-Control": "no-store"})


@app.post("/assistant/query")
def assistant_query(request: AssistantRequest):
    reply = assistant_runtime.answer(request, load_assistant_catalog, execute_assistant_plan)
    return JSONResponse(reply.body, status_code=reply.http_status, headers=reply.headers)
