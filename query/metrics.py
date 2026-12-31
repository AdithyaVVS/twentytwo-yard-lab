"""Every column the engine can return: SQL over the grouped innings (alias s) and its meaning."""

_BOUNDARY_RUNS = "(4 * sum(s.fours) + 6 * sum(s.sixes))"
_BOUNDARIES = "(sum(s.fours) + sum(s.sixes))"


def _ratio(top, bottom, scale=1):
    return f"round({scale}.0 * {top} / nullif({bottom}, 0), 2)::float"


BATTING = {
    "innings": ("count(*)::int", "Innings in which the player batted"),
    "not_outs": ("count(*) FILTER (WHERE NOT s.is_out)::int", "Innings ended not out"),
    "runs": ("sum(s.runs)::int", "Runs off the bat"),
    "balls": ("sum(s.balls)::int", "Balls faced, excluding wides"),
    "highest": ("max(s.runs)::int", "Highest score"),
    "average": (_ratio("sum(s.runs)", "count(*) FILTER (WHERE s.is_out)"), "Runs per dismissal"),
    "strike_rate": (_ratio("sum(s.runs)", "sum(s.balls)", 100), "Runs per 100 balls"),
    "hundreds": ("count(*) FILTER (WHERE s.runs >= 100)::int", "Scores of 100 or more"),
    "fifties": ("count(*) FILTER (WHERE s.runs BETWEEN 50 AND 99)::int", "Scores from 50 to 99"),
    "ducks": ("count(*) FILTER (WHERE s.runs = 0 AND s.is_out)::int", "Out without scoring"),
    "fours": ("sum(s.fours)::int", "Fours hit to the boundary"),
    "sixes": ("sum(s.sixes)::int", "Sixes"),
    "dot_percentage": (_ratio("sum(s.dots)", "sum(s.balls)", 100),
                       "Share of balls faced with no run off the bat"),
    "boundary_run_percentage": (_ratio(_BOUNDARY_RUNS, "sum(s.runs)", 100),
                                "Share of runs that came in fours and sixes"),
    "balls_per_boundary": (_ratio("sum(s.balls)", _BOUNDARIES), "Balls faced per four or six"),
    "non_boundary_strike_rate": (
        _ratio(f"(sum(s.runs) - {_BOUNDARY_RUNS})", f"(sum(s.balls) - {_BOUNDARIES})", 100),
        "Strike rate on balls that were not hit for four or six"),
}

BOWLING = {
    "innings": ("count(*)::int", "Innings in which the player bowled"),
    "balls": ("sum(s.balls)::int", "Legal balls bowled"),
    "runs": ("sum(s.runs)::int", "Runs conceded, excluding byes, leg byes and penalties"),
    "wickets": ("sum(s.wickets)::int", "Wickets credited to the bowler"),
    "average": (_ratio("sum(s.runs)", "sum(s.wickets)"), "Runs conceded per wicket"),
    "economy": (_ratio("sum(s.runs)", "sum(s.balls)", 6), "Runs conceded per six balls"),
    "strike_rate": (_ratio("sum(s.balls)", "sum(s.wickets)"), "Balls per wicket"),
    "four_wicket_hauls": ("count(*) FILTER (WHERE s.wickets >= 4)::int",
                          "Innings with four or more wickets"),
    "dot_percentage": (_ratio("sum(s.dots)", "sum(s.balls)", 100),
                       "Share of legal balls with no run off the bat"),
    "best": ("(array_agg(s.wickets || '/' || s.runs ORDER BY s.wickets DESC, s.runs))[1]",
             "Best figures in an innings"),
}

METRICS = {"batting": BATTING, "bowling": BOWLING}
UNSORTABLE = {"best"}
DEFAULT_SORT = {"batting": "runs", "bowling": "wickets"}
