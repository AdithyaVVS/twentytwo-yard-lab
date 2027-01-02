"""Provider-neutral plan execution; no external model API or public endpoint yet."""
from __future__ import annotations

from typing import Protocol

from assistant.contracts import (
    AssistantRequest, Catalog, ClarifyPlan, InvalidPlan, MetricPlan, PlayerStatsPlan,
    RankingPlan, UnsupportedPlan, parse_plan,
)
from assistant.intent_checks import check_intent, preflight_intent, simple_player_plan
from query.engine import BadQuery, run
from query.metrics import METRICS
from query.players import search

# User-visible messages are controlled by application code, not by model output.
CLARIFY = {
    "ambiguous_metric": "Which statistic should determine the ranking: runs, average, strike rate, wickets, or another supported metric?",
    "ambiguous_discipline": "Are you asking about batting or bowling?",
    "ambiguous_filter": "Please specify the season, team, venue, or match situation you mean.",
    "missing_minimum": "What minimum sample should we use for this rate-based ranking, such as runs, innings, balls, or wickets?",
    "player_name_needed": "Which player's IPL statistics would you like to see?",
    "other": "Could you make the cricket statistics question more specific?",
}
UNSUPPORTED = {
    "other_format": "This assistant covers the men's IPL dataset only, not Tests, ODIs or other competitions.",
    "unsupported_statistic": "That statistic is not available in the current query engine.",
    "unsupported_operation": "I can run one supported statistical query, look up one player, or explain a metric. This operation is not supported yet.",
    "out_of_scope": "I can help with IPL statistics from the recorded dataset.",
}
RATE_METRICS = frozenset({
    "average", "strike_rate", "economy", "dot_percentage",
    "boundary_run_percentage", "balls_per_boundary", "non_boundary_strike_rate",
})
PLAYER_SEARCH_LIMIT = 20


class PlannerUnavailable(RuntimeError):
    """Future provider adapters raise this for expected timeouts/quota failures."""


class Planner(Protocol):
    def plan(self, question: str, catalog: Catalog) -> str:
        """Return one JSON action; no SQL or statistical answer."""
        ...


def _clarify(reason: str, message: str, **extra) -> dict:
    return {"status": "clarify", "reason": reason, "message": message, **extra}


def _validate_scope(query, catalog: Catalog) -> dict | None:
    f = query.filters
    c = catalog.coverage
    # Don't silently narrow an explicitly requested period.
    if any(y is not None and not c.first_season <= y <= c.last_season
           for y in (f.season_from, f.season_to)):
        return {
            "status": "unsupported",
            "reason": "outside_coverage",
            "message": "The requested seasons extend outside recorded IPL coverage.",
            "coverage": c.model_dump(mode="json"),
        }
    for field, value, choices in (
        ("team", f.team, catalog.teams),
        ("opposition", f.opposition, catalog.teams),
        ("ground", f.ground, catalog.grounds),
    ):
        if value is not None and value not in choices:
            return _clarify("unknown_filter", f"Please choose a recorded {field} from the dataset.", field=field)
    return None


def _normalized_name(name: str) -> str:
    return " ".join(name.casefold().split())


def execute_raw_plan(raw: str, catalog: Catalog, conn=None) -> dict:
    """Validate before touching database; return data from server code only.

    conn is an existing read-only or lazy connection supplied by the caller.
    No connection is needed for clarification, unsupported or metric replies.
    This is deliberately internal: do not expose an arbitrary plan endpoint.
    """
    try:
        plan = parse_plan(raw)
    except InvalidPlan:
        return {
            "status": "invalid_plan",
            "message": "The proposed statistical query could not be validated.",
        }

    if isinstance(plan, ClarifyPlan):
        return _clarify(plan.reason, CLARIFY[plan.reason])
    if isinstance(plan, UnsupportedPlan):
        return {"status": "unsupported", "reason": plan.reason, "message": UNSUPPORTED[plan.reason]}
    if isinstance(plan, MetricPlan):
        return {
            "status": "ok", "action": "metric_definition",
            "discipline": plan.discipline, "metric": plan.metric,
            "definition": METRICS[plan.discipline][plan.metric][1],
        }

    query = plan.query
    scope_error = _validate_scope(query, catalog)
    if scope_error:
        return scope_error

    if isinstance(plan, RankingPlan) and query.sort_by in RATE_METRICS:
        if not any(v > 0 for v in query.minimum.model_dump(exclude_none=True).values()):
            return _clarify("missing_minimum", CLARIFY["missing_minimum"])

    player = None
    if isinstance(plan, PlayerStatsPlan):
        candidates = search(conn, plan.player_name, limit=PLAYER_SEARCH_LIMIT)
        exact = [r for r in candidates if _normalized_name(r["name"]) == _normalized_name(plan.player_name)]
        # Registry names are not unique. Prefer an exact match only if unique;
        # otherwise a single search hit can be shown with its resolved name.
        possible = exact if exact else candidates
        if not possible:
            return _clarify("player_not_found", "No recorded player matched that name. Please specify another name.")
        if len(possible) != 1:
            return _clarify(
                "ambiguous_player", "Several registry identities match this name. Choose the intended player profile.",
                candidates=possible,
                candidates_may_be_truncated=len(candidates) == PLAYER_SEARCH_LIMIT,
            )
        player = possible[0]

    try:
        result = run(conn, query, player_id=player["player_id"] if player else None)
    except BadQuery:
        # Catalog may be stale after a refresh. Do not leak engine exceptions.
        return _clarify("query_not_available", "That query could not be applied to the current dataset. Please revise the filters.")

    answer = {
        "status": "ok", "action": plan.action,
        "query": query.model_dump(mode="json", exclude_none=True),
        "coverage": catalog.coverage.model_dump(mode="json"),
        "total": result["total"], "rows": result["rows"],
        "definition": METRICS[query.discipline][query.sort_by][1],
    }
    if player is not None:
        answer["player"] = player
    # An empty result remains an empty result; no output invented.
    return answer


def answer_question(request: AssistantRequest, planner: Planner, catalog: Catalog, conn=None) -> dict:
    """Entry point for a future LLM or a deterministic mock planner."""
    early = preflight_intent(request.question, catalog)
    if early is not None:
        return early
    local = simple_player_plan(request.question, catalog)
    if local is not None:
        return execute_raw_plan(local, catalog, conn)
    try:
        raw = planner.plan(request.question, catalog)
    except PlannerUnavailable:
        return {"status": "unavailable", "message": "The statistical assistant is temporarily unavailable. Use the Stats Explorer directly."}
    return check_intent(request.question, raw, catalog) or execute_raw_plan(raw, catalog, conn)
