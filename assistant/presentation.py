"""The Lab Analyst's deterministic editorial layer.

Consumes ONLY validated/executed result objects. No model prose, SQL, extra
database queries or inferred player facts. Every cricket number is a returned
value or arithmetic over displayed rows.
"""
from decimal import Decimal
from math import isfinite

from assistant.contracts import MAX_QUESTION_CHARS

IDENTITY = "The Lab Analyst"
FEATURE_NAME = "Ask the Lab"

LABELS = {
    "innings": "innings", "not_outs": "not-outs", "runs": "runs",
    "balls": "balls faced", "highest": "highest score", "average": "batting average",
    "strike_rate": "batting strike rate", "hundreds": "centuries", "fifties": "fifties",
    "ducks": "ducks", "fours": "fours", "sixes": "sixes",
    "dot_percentage": "dot-ball percentage", "boundary_run_percentage": "boundary-run percentage",
    "balls_per_boundary": "balls per boundary", "non_boundary_strike_rate": "non-boundary strike rate",
    "wickets": "wickets", "economy": "economy rate", "four_wicket_hauls": "four-wicket hauls",
    "best": "best bowling figures",
}
BOWLING_LABELS = {"balls": "legal balls bowled", "runs": "runs conceded",
                  "average": "bowling average", "strike_rate": "bowling strike rate"}
RATES = {"average", "strike_rate", "economy", "dot_percentage",
         "boundary_run_percentage", "balls_per_boundary", "non_boundary_strike_rate"}
PERCENTAGES = {"dot_percentage", "boundary_run_percentage"}

CLARIFICATIONS = {
    "ambiguous_metric": ("What's our measure of greatness?",
        "The answer changes depending on what we value. Should we rank by scoring speed, runs, average, wickets, or another specific metric?"),
    "ambiguous_discipline": ("Bat or ball?",
        "Are we comparing batting or bowling? Average and strike rate mean different things for each."),
    "ambiguous_filter": ("Let's narrow it down",
        "Which season, franchise, opponent, venue or match situation do you have in mind?"),
    "missing_minimum": ("A fair sample makes a better leaderboard",
        "One exceptional innings can skew a rate-based ranking. Tell me the minimum runs, innings, balls or wickets you want to require in the selected sample."),
    "player_name_needed": ("Who are we looking at?", "Tell me which IPL player you mean."),
    "ambiguous_player": ("More than one player matches",
        "I found multiple recorded identities. Choose the intended profile; I won't guess which player you mean."),
    "player_not_found": ("No matching player found",
        "That name didn't match a recorded player. Try their full name or the name used on the Stats Explorer."),
    "unknown_filter": ("Let's check that filter",
        "I couldn't match a team, opposition or ground to the recorded catalog. Use the name listed in the Stats Explorer."),
    "player_intent_mismatch": ("Let's keep the correct player in focus",
        "The proposed statistical query didn't preserve the player you named or added an unrequested franchise. I haven't run that query. Try rephrasing or open the player's profile."),
    "team_role_mismatch": ("Playing for or playing against?",
        "The proposed filters don't match the team or opponent you explicitly named. I haven't run that query. Retry the question or use the Stats Explorer to select the intended filters."),
    "team_role_ambiguous": ("Which franchise and which opponent?",
        "Please name one franchise the player represented and/or one opponent. Multiple or negated team choices are not supported by the current filter."),
    "query_not_available": ("That combination didn't work",
        "Try adjusting the filters. I won't fill in missing figures."),
}
UNSUPPORTED_TEXT = {
    "other_format": ("Outside the IPL", "I'd love to explore that debate, but this version of the Lab covers recorded men's IPL cricket only. Tests, ODIs and other competitions aren't in this database."),
    "unsupported_statistic": ("Not a supported statistic yet", "The current query engine doesn't calculate that statistic or split. I won't substitute a different metric and pretend it's the same analysis."),
    "unsupported_operation": ("That needs a deeper analysis", "I can rank players, look up one player's figures, or explain a metric. That operation requires a capability the Lab doesn't have yet."),
    "outside_coverage": ("Outside recorded coverage", "Part of the requested period is outside the dataset. I won't silently shorten the period and call it a complete result."),
    "out_of_scope": ("Cricket is my territory", "I'm here to investigate IPL statistics, not to answer unrelated questions."),
}
METRIC_NOTES = {
    ("batting", "average"): "Average reflects dismissals as well as scoring. A player can have a high average without having scored the most runs.",
    ("batting", "strike_rate"): "Strike rate measures scoring speed, not how long a batter survives.",
    ("bowling", "average"): "Lower means fewer runs conceded per credited wicket. It is not the same as economy.",
    ("bowling", "strike_rate"): "A lower bowling strike rate means fewer legal balls per credited wicket; batting strike rate works differently.",
    ("bowling", "economy"): "Economy measures run prevention, not wicket-taking. A bowler can be economical without leading the wickets table.",
    ("batting", "dot_percentage"): "This definition uses balls faced with no runs off the bat, not necessarily scoreless team deliveries.",
    ("bowling", "dot_percentage"): "This definition uses legal balls with no runs off the bat; it is not identical to deliveries with zero total runs.",
    ("batting", "non_boundary_strike_rate"): "Both boundary runs and boundary balls are excluded; dot balls remain in this calculation.",
    ("batting", "boundary_run_percentage"): "This measures dependence on boundary runs, not how frequently boundaries are hit.",
    ("batting", "balls_per_boundary"): "Smaller values mean a boundary is hit more frequently on average.",
}


def label(discipline, metric):
    return BOWLING_LABELS.get(metric, LABELS.get(metric, metric)) if discipline == "bowling" else LABELS.get(metric, metric)


def number(value, metric=None):
    if value is None:
        return "not defined"
    if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool) and isfinite(value):
        if metric in RATES:
            return f"{value:,.2f}" + ("%" if metric in PERCENTAGES else "")
        return f"{value:,.0f}" if isinstance(value, int) else f"{value:,}"
    return str(value)


def _numeric(value):
    return isinstance(value, (int, float, Decimal)) and not isinstance(value, bool) and isfinite(value)


def _who(row):
    return row["player"] + (f" ({row['season']})" if row.get("season") is not None else "")


def _pack(title, takeaway, observations=None, context=None, suggestions=None):
    return {
        "identity": IDENTITY,
        "title": title,
        "takeaway": takeaway,
        "observations": observations or [],
        "context": context or [],
        "suggestions": suggestions or [],
    }


def _coverage(result):
    c = result.get("coverage")
    if not c:
        return []
    return [f"Recorded men's IPL: {c['first_season']}–{c['last_season']} · {c['source']} · Last match {c['latest_match']}"]


def _filter_parts(query):
    """Human-readable and prompt-ready forms from validated filters only."""
    f = query["filters"]
    contexts, phrases = [], []
    start, end = f.get("season_from"), f.get("season_to")
    if start is not None and end is not None:
        seasons = str(start) if start == end else f"{start}–{end}"
        contexts.append(f"Season: {seasons}")
        phrases.append(f"in IPL season {start}" if start == end else f"from season {start} through {end}")
    elif start is not None:
        contexts.append(f"Seasons: {start} onward")
        phrases.append(f"from IPL season {start} onward")
    elif end is not None:
        contexts.append(f"Seasons: through {end}")
        phrases.append(f"through IPL season {end}")
    for key, context_label, prefix in (("team", "Team", "for"), ("opposition", "Opposition", "against"), ("ground", "Venue", "at")):
        if f.get(key) is not None:
            contexts.append(f"{context_label}: {f[key]}")
            phrases.append(f"{prefix} {f[key]}")
    innings = f.get("innings")
    if innings is not None:
        situation = ("Batting first" if innings == 1 else "Chasing") if query["discipline"] == "batting" else ("Bowling in the first innings" if innings == 1 else "Bowling in the second innings")
        contexts.append(situation)
        phrases.append(f"while {situation.lower()}")
    if f.get("results"):
        results = {"won":"won", "lost":"lost", "tied":"tied", "no result":"had no result"}
        chosen = " or ".join(results[k] for k in dict.fromkeys(f["results"]))
        contexts.append(f"Team result: {chosen}")
        phrases.append(f"in matches with team result {chosen}")
    if f.get("playoffs") is not None:
        part = "Playoffs only" if f["playoffs"] else "League matches only"
        contexts.append(part)
        phrases.append("in playoffs only" if f["playoffs"] else "in league matches only")
    if f.get("positions"):
        positions = " or ".join(str(p) for p in sorted(set(f["positions"])))
        contexts.append(f"Batting positions: {positions}")
        phrases.append(f"batting at position {positions}")
    minimum = query["minimum"]
    if any(minimum.values()):
        bits = []
        for key, val in minimum.items():
            if val:
                desc = label(query["discipline"], key)
                bits.append(f"{val:,} {desc}")
        contexts.append("Minimum within filters: " + " and ".join(bits))
        phrases.append("with at least " + " and ".join(bits) + " within those filters")
    return contexts, phrases


def _suggestion(label_text, question):
    return {"label": label_text, "question": question} if len(question) <= MAX_QUESTION_CHARS else None


def _ranking_suggestions(query):
    d = query["discipline"]
    _, phrases = _filter_parts(query)
    has_minimum = any(query["minimum"].values())
    if d == "batting":
        candidates = ["runs", "sixes", "strike_rate", "average"] if has_minimum else ["runs", "sixes", "hundreds"]
    else:
        candidates = ["wickets", "economy", "average", "strike_rate"] if has_minimum else ["wickets", "four_wicket_hauls", "balls"]
    suggestions = []
    for metric in candidates:
        if metric == query["sort_by"]:
            continue
        direction = "lowest" if d == "bowling" and metric in {"economy", "average", "strike_rate"} else "highest"
        group = f"{d} player-seasons" if query["group_by"] == "player_season" else ("batters" if d == "batting" else "bowlers")
        question = " ".join([f"Rank the top {min(5, query['limit'])} IPL {group} by {direction} {label(d, metric)}", *phrases]) + "."
        item = _suggestion(f"Rank by {label(d, metric)}", question)
        if item:
            suggestions.append(item)
        if len(suggestions) == 2:
            break
    return suggestions


def _player_suggestions(result, query):
    name = result["player"]["name"]
    d = query["discipline"]
    if query["group_by"] == "player_season" or query["filters"] or query["minimum"]:
        candidates = [("See career figures", f"Show {name}'s IPL career {d} statistics.")]
    else:
        metric = "runs" if d == "batting" else "wickets"
        candidates = [("Explore peak seasons", f"Show {name}'s top 5 IPL {d} seasons ranked by most {metric}.")]
    return [s for title, q in candidates if (s := _suggestion(title, q))]


def _ranking(result, query, context):
    rows, total = result["rows"], result["total"]
    metric, d = query["sort_by"], query["discipline"]
    title = f"{'Batting' if d == 'batting' else 'Bowling'} · {label(d, metric).capitalize()}"
    suggestions = _ranking_suggestions(query)
    if not rows:
        return _pack(title, "No recorded rows meet this combination of filters and minimums. That's an empty result, not evidence that the players never appeared.", context=context, suggestions=suggestions)
    lead = rows[0]
    val = lead.get(metric)
    if not _numeric(val):
        return _pack(title, f"The selected {label(d, metric)} is undefined for the first returned row. Undefined values cannot establish a leader.", context=context, suggestions=suggestions)
    if d == "batting" and metric == "strike_rate" and query["order"] == "desc":
        takeaway = f"{_who(lead)} sets the pace in this ranking with a strike rate of {number(val, metric)}."
    elif d == "bowling" and metric == "economy" and query["order"] == "asc":
        takeaway = f"{_who(lead)} has the lowest economy in this ranked result: {number(val, metric)} runs per six legal balls."
    else:
        takeaway = f"{_who(lead)} is first in this ranking for {'highest' if query['order'] == 'desc' else 'lowest'} {label(d, metric)}, at {number(val, metric)}."
    observations = []
    if len(rows) >= 2 and _numeric(rows[1].get(metric)):
        second = rows[1]
        gap = abs(Decimal(str(val)) - Decimal(str(second[metric])))
        if gap == 0:
            takeaway = f"{_who(lead)} and {_who(second)} are level on {label(d, metric)} at {number(val, metric)} in the displayed ranking."
            observations.append("At the displayed precision, listing order alone does not establish an advantage.")
        else:
            rate_units = {
                "average": "runs per dismissal" if d == "batting" else "runs per wicket",
                "strike_rate": "strike-rate points" if d == "batting" else "balls per wicket",
                "economy": "runs per six legal balls", "balls_per_boundary": "balls per boundary",
                "non_boundary_strike_rate": "strike-rate points",
            }
            unit = "percentage points" if metric in PERCENTAGES else rate_units.get(metric, "runs" if metric == "highest" else label(d, metric))
            gap_text = number(gap, metric if metric in RATES - PERCENTAGES else None)
            if metric in PERCENTAGES:
                gap_text = f"{gap:,.2f}"
            observations.append(f"The gap to {_who(second)} in the next displayed row is {gap_text} {unit}.")
    volume = "runs" if d == "batting" else "wickets"
    if metric != volume:
        comparable = [r for r in rows if _numeric(r.get(volume))]
        if comparable and _numeric(lead.get(volume)):
            most = max(comparable, key=lambda r: r[volume])
            if most[volume] > lead[volume]:
                observations.append(f"Among the displayed rows, {_who(most)} has {number(most[volume])} {volume}, compared with {number(lead[volume])} for {_who(lead)}. Volume and {label(d, metric)} tell different stories.")
    return _pack(title, takeaway, observations, context, suggestions)


def _player(result, query, context):
    rows = result["rows"]
    d, metric = query["discipline"], query["sort_by"]
    name = result["player"]["name"]
    title = f"{name} · {d.capitalize()}"
    suggestions = _player_suggestions(result, query)
    if not rows:
        return _pack(title, f"I found {name}, but no recorded figures meet the selected filters and minimums.", context=context, suggestions=suggestions)
    row = rows[0]
    if query["group_by"] == "player_season":
        return _pack(title, f"{_who(row)} is the first displayed season when ordered by {'highest' if query['order']=='desc' else 'lowest'} {label(d, metric)}: {number(row.get(metric), metric)}.", context=context, suggestions=suggestions)
    if d == "batting":
        takeaway = f"{name} scored {number(row['runs'])} runs in {number(row['innings'])} recorded batting innings within this sample. Batting average: {number(row['average'], 'average')}; strike rate: {number(row['strike_rate'], 'strike_rate')}."
    else:
        takeaway = f"{name} took {number(row['wickets'])} credited wickets in {number(row['innings'])} recorded bowling innings within this sample. Economy: {number(row['economy'], 'economy')}."
    return _pack(title, takeaway, context=context, suggestions=suggestions)


def present(result):
    """Decorate verified result; never mutate the engine rows or the query."""
    status = result.get("status")
    if status == "clarify":
        title, text = CLARIFICATIONS.get(result.get("reason"), ("Let's make the question more specific", result["message"]))
        expected = result.get("expected_filters", {})
        context = [f"{'Team' if key == 'team' else 'Opposition'} requested: {value}" for key, value in expected.items()]
        if result.get("expected_player"):
            context.append("Player requested: " + result["expected_player"])
        return _pack(title, text, context=context)
    if status == "unsupported":
        if result.get("operation") == "player_comparison":
            return _pack("One player at a time, for now",
                         "Side-by-side player comparisons aren't available yet. Ask for each player's career statistics separately.")
        title, text = UNSUPPORTED_TEXT.get(result.get("reason"), ("Not supported yet", result["message"]))
        return _pack(title, text, context=_coverage(result))
    if status != "ok":
        return _pack("Couldn't complete the analysis", result.get("message", "Please try the Stats Explorer."))
    if result["action"] == "metric_definition":
        key = (result["discipline"], result["metric"])
        note = METRIC_NOTES.get(key)
        return _pack(label(*key).capitalize(), result["definition"], [note] if note else [])
    query = result["query"]
    context, _ = _filter_parts(query)
    if not context:
        context = ["All recorded seasons; no situation or sample filters"]
    elif not query["filters"]:
        context.insert(0, "All recorded seasons")
    context.append(f"Ordered by {'highest' if query['order'] == 'desc' else 'lowest'} {label(query['discipline'], query['sort_by'])}")
    unit = "player-season rows" if query["group_by"] == "player_season" else ("batters" if query["discipline"] == "batting" else "bowlers")
    context.append(f"Showing {len(result['rows'])} of {result['total']:,} qualifying {unit}")
    context.extend(_coverage(result))
    return _player(result, query, context) if result["action"] == "player_stats" else _ranking(result, query, context)
