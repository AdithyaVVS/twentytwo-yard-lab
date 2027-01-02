"""Evidence-backed narrative invariants: no provider or database necessary."""
from copy import deepcopy
from decimal import Decimal

import pytest

from assistant.contracts import AssistantRequest, parse_plan
from assistant.evaluation import CASES, EXTENDED_CASES, assess
from assistant.presentation import IDENTITY, present
from query.spec import StatsQuery

COVERAGE = {"first_season": 2008, "last_season": 2026,
            "latest_match": "2026-05-31", "source": "Cricsheet"}


def ranking(rows=None, *, total=27, **query):
    spec = StatsQuery.model_validate({
        "discipline": "batting", "sort_by": "strike_rate", "limit": 5,
        "filters": {"innings": 2, "results": ["won"]}, "minimum": {"runs": 1000}, **query,
    }).model_dump(mode="json", exclude_none=True)
    return {"status": "ok", "action": "rankings", "coverage": COVERAGE,
            "query": spec, "total": total,
            "rows": [
                {"player":"V Sehwag","runs":1065,"strike_rate":174.3},
                {"player":"SA Yadav","runs":1348,"strike_rate":166.83},
                {"player":"YK Pathan","runs":1193,"strike_rate":159.92},
                {"player":"JC Buttler","runs":1607,"strike_rate":156.93},
                {"player":"Ishan Kishan","runs":1055,"strike_rate":155.15},
            ] if rows is None else rows}


def test_cricket_takeaway_gap_and_volume_contrast_are_grounded():
    result = ranking()
    before = deepcopy(result)
    p = present(result)
    assert p["identity"] == IDENTITY
    assert "V Sehwag" in p["takeaway"] and "174.30" in p["takeaway"]
    assert "7.47" in p["observations"][0] and "SA Yadav" in p["observations"][0]
    assert "Among the displayed rows" in p["observations"][1]
    assert "JC Buttler" in p["observations"][1] and "1,607" in p["observations"][1]
    assert "1,065" in p["observations"][1]
    assert any("Showing 5 of 27" in s for s in p["context"])
    assert "Chasing" in p["context"]
    assert any("won" in s for s in p["context"])
    assert any("1,000 runs" in s for s in p["context"])
    assert any("Cricsheet" in s and "2026-05-31" in s for s in p["context"])
    assert result == before


def test_follow_up_questions_are_self_contained_and_preserve_filters():
    result = ranking(filters={"season_from":2015,"season_to":2020,"team":"Royal Challengers Bengaluru",
                              "opposition":"Mumbai Indians","ground":"Wankhede Stadium",
                              "innings":1,"results":["won","tied"],"playoffs":True,
                              "positions":[4,5]}, minimum={"runs":100,"innings":5})
    p = present(result)
    assert p["suggestions"]
    for item in p["suggestions"]:
        question = item["question"]
        AssistantRequest(question=question)
        for s in ("IPL", "2015", "2020", "Royal Challengers Bengaluru", "Mumbai Indians", "Wankhede Stadium",
                  "batting first", "won or tied", "playoffs only", "position 4 or 5", "100 runs", "5 innings"):
            assert s in question
    assert any("Playoffs only" in s for s in p["context"])


def test_tied_leaders_not_called_uniquely_best():
    result = ranking(rows=[{"player":"A","runs":50,"strike_rate":125.0},
                           {"player":"B","runs":60,"strike_rate":125.0}], total=2)
    p = present(result)
    assert "A and B are level" in p["takeaway"]
    assert "does not establish an advantage" in p["observations"][0]
    assert "best batter" not in p["takeaway"]


def test_undefined_rate_does_not_create_leader():
    p = present(ranking(rows=[{"player":"A","runs":1200,"strike_rate":None}], total=1))
    assert "undefined" in p["takeaway"]
    assert not p["observations"]


def test_no_qualifying_rows_and_nonzero_minimum():
    p = present(ranking(rows=[], total=0))
    assert "No recorded rows" in p["takeaway"]
    assert "Showing 0 of 0" in " ".join(p["context"])


def test_single_displayed_row_no_comparison():
    p = present(ranking(rows=[{"player":"A","runs":1000,"strike_rate":80}], total=20, limit=1))
    assert "80.00" in p["takeaway"] and not p["observations"]
    assert "Showing 1 of 20" in " ".join(p["context"])


def test_bowling_rate_lowest_and_correct_units():
    result = ranking(discipline="bowling", sort_by="economy", order="asc",
                     minimum={"balls":1000}, filters={}, total=85,
                     rows=[{"player":"M Muralitharan","wickets":63,"economy":6.68},
                           {"player":"SP Narine","wickets":207,"economy":6.79}])
    p = present(result)
    assert "lowest economy" in p["takeaway"] and "6.68 runs per six legal balls" in p["takeaway"]
    assert "0.11 runs per six legal balls" in p["observations"][0]
    assert "207 wickets" in p["observations"][1]
    assert any("1,000 legal balls bowled" in s for s in p["context"])


def test_percent_gap_is_percentage_points():
    p = present(ranking(sort_by="dot_percentage", order="asc",
                        rows=[{"player":"A","runs":1000,"dot_percentage":20.25},
                              {"player":"B","runs":1000,"dot_percentage":25.5}], total=2))
    assert "20.25%" in p["takeaway"]
    assert "5.25 percentage points" in p["observations"][0]


def test_volume_zero_is_not_missing():
    p = present(ranking(sort_by="ducks", order="asc", rows=[{"player":"A","runs":1000,"ducks":0}],
                        total=1))
    assert "at 0." in p["takeaway"]


def test_player_summary_and_season_label():
    result = ranking(sort_by="runs", rows=[{"player":"V Kohli","runs":973,
                        "innings":16,"average":81.08,"strike_rate":152.03}], total=1,
                     filters={"season_from":2016,"season_to":2016}, minimum={})
    result["action"] = "player_stats"
    result["player"] = {"name":"V Kohli","player_id":"id"}
    p = present(result)
    assert "973 runs" in p["takeaway"] and "16 recorded batting innings" in p["takeaway"]
    assert "81.08" in p["takeaway"] and "152.03" in p["takeaway"]
    assert "career" in p["suggestions"][0]["question"]
    result["query"]["group_by"] = "player_season"
    result["rows"][0]["season"] = 2016
    assert "V Kohli (2016)" in present(result)["takeaway"]


def test_bowler_player_summary_and_missing_values():
    result = ranking(discipline="bowling", sort_by="wickets", rows=[{"player":"A",
                 "wickets":0,"innings":3,"economy":None}], total=1, filters={}, minimum={})
    result["action"] = "player_stats"
    result["player"] = {"name":"A"}
    p = present(result)
    assert "0 credited wickets" in p["takeaway"] and "not defined" in p["takeaway"]
    result["rows"] = []
    result["total"] = 0
    assert "no recorded figures" in present(result)["takeaway"]


def test_metric_note_stays_grounded_and_clarification_is_natural():
    p = present({"status":"ok","action":"metric_definition","discipline":"bowling",
                 "metric":"economy","definition":"Runs conceded per six balls"})
    assert p["takeaway"] == "Runs conceded per six balls"
    assert "not wicket-taking" in p["observations"][0]
    clarification = present({"status":"clarify","reason":"missing_minimum","message":"sample"})
    assert "minimum" in clarification["takeaway"]
    assert not clarification["suggestions"]
    unsupported = present({"status":"unsupported","reason":"other_format","message":"IPL only"})
    assert "IPL cricket only" in unsupported["takeaway"]


def test_no_rate_followups_without_explicit_minimum():
    p = present(ranking(sort_by="runs", minimum={}, rows=[{"player":"A","runs":1}]))
    assert p["suggestions"]
    assert all("strike rate" not in i["question"] and "average" not in i["question"]
               for i in p["suggestions"])


def test_extended_suite_is_distinct_and_all_expected_queries_validate():
    import json
    assert len(EXTENDED_CASES) == 12
    ids = [c.id for c in (*CASES, *EXTENDED_CASES)]
    assert len(ids) == len(set(ids))
    for case in EXTENDED_CASES:
        AssistantRequest(question=case.question)
        if case.query:
            plan = {"action":case.action,"query":case.query}
            if case.player:
                plan["player_name"] = case.player
            parse_plan(json.dumps(plan))


def test_extended_grouped_player_limit_checked():
    case = next(c for c in EXTENDED_CASES if c.id == "player_peak_seasons")
    result = {"status":"ok","action":"player_stats","player":{"name":case.player},"query":deepcopy(case.query)}
    assert assess(case, result)[0]
    result["query"]["limit"] = 20
    assert not assess(case, result)[0]


def test_evaluation_set_filter_order_is_semantically_equivalent():
    case = next(c for c in EXTENDED_CASES if c.id == "result_union")
    result = {"status":"ok","action":"rankings","query":deepcopy(case.query)}
    result["query"]["filters"]["results"] = ["tied","lost","lost"]
    assert assess(case, result)[0]
    result["query"]["filters"]["results"] = ["won"]
    assert not assess(case, result)[0]
