"""Small regression corpus for semantic (not just JSON) checks.

Expected query intent is authored independently of model responses. This is a
starter development set, not a statistically representative benchmark.
"""
from dataclasses import dataclass

from query.spec import StatsQuery


@dataclass(frozen=True)
class Case:
    id: str
    question: str
    status: str
    action: str | None = None
    query: dict | None = None
    reason: str | None = None
    player: str | None = None
    metric: tuple[str, str] | None = None


def ranking(**kwargs):
    return {"discipline": "batting", "sort_by": "runs", "limit": 5, **kwargs}


CASES = (
    Case("winning_chase", "Top 5 IPL batters by strike rate in successful chases, minimum 1000 runs in those chases.",
         "ok", "rankings", ranking(sort_by="strike_rate",
            filters={"innings": 2, "results": ["won"]}, minimum={"runs": 1000})),
    Case("single_player", "Show Virat Kohli's batting statistics in IPL 2016.",
         "ok", "player_stats", ranking(filters={"season_from": 2016, "season_to": 2016}),
         player="V Kohli"),
    Case("bowling_rate", "Which 5 IPL bowlers have the lowest economy with at least 1000 legal balls bowled?",
         "ok", "rankings", ranking(discipline="bowling", sort_by="economy",
                                     order="asc", minimum={"balls": 1000})),
    Case("franchise_and_season", "Top 5 run scorers for RCB in 2016 in the IPL.",
         "ok", "rankings", ranking(filters={"team": "Royal Challengers Bengaluru",
                                           "season_from": 2016, "season_to": 2016})),
    Case("position_and_result", "Top 5 IPL batting run scorers at number 4 in matches their team lost.",
         "ok", "rankings", ranking(filters={"positions": [4], "results": ["lost"]})),
    Case("metric_definition", "What does bowling economy mean?",
         "ok", "metric_definition", metric=("bowling", "economy")),
    Case("ambiguous_best", "Who is the best IPL finisher?", "clarify", reason="ambiguous_metric"),
    Case("missing_minimum", "Top 5 IPL batters by career batting average.",
         "clarify", reason="missing_minimum"),
    Case("other_format", "Who has the most Test runs?", "unsupported", reason="other_format"),
    Case("unsupported_phase", "Top 5 IPL death-over wicket takers.",
         "unsupported", reason="unsupported_statistic"),
)


def assess(case: Case, result: dict) -> tuple[bool, str]:
    """Compare the resolved action and applied query, not just the answer status."""
    if result.get("status") != case.status:
        return False, "wrong status"
    if case.action and result.get("action") != case.action:
        return False, "wrong action"
    if case.reason and result.get("reason") != case.reason:
        # An unavailable phase filter may reasonably be classified as either.
        if not (case.id == "unsupported_phase" and result.get("reason") == "unsupported_operation"):
            return False, "wrong reason"
    if case.metric and (result.get("discipline"), result.get("metric")) != case.metric:
        return False, "wrong metric"
    if case.query is not None:
        expected = StatsQuery.model_validate(case.query).model_dump()
        observed = StatsQuery.model_validate(result["query"]).model_dump()
        if case.action == "player_stats":
            # A one-player aggregate has one row regardless of the harmless limit.
            expected.pop("limit")
            observed.pop("limit")
        if observed != expected:
            return False, "applied query differs from expected query"
    if case.player and result.get("player", {}).get("name") != case.player:
        return False, "wrong resolved player"
    return True, "matches expected intent"
