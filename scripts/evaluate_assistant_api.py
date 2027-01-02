"""Evaluate the live local API using the new or original intent development set.

Requests are paced and charged through the public API's persistent quota;
no Groq secret is needed in this terminal. No auto retry or provider fallback.
"""
import argparse
import json
import time
import httpx

from assistant.evaluation import CASES, EXTENDED_CASES, assess
from assistant.presentation import IDENTITY

BASE = "http://127.0.0.1:8000"
INTERVAL = 35


def check_player_response(client, result):
    """Cross-check player identity and profile-compatible query shapes."""
    from urllib.parse import quote
    player, rows, q = result["player"], result["rows"], result["query"]
    if any(row.get("player_id") != player["player_id"] for row in rows):
        return False, "player registry identity cross-check failed"

    filters = q["filters"]
    one_season = (set(filters) == {"season_from", "season_to"}
                  and filters["season_from"] == filters["season_to"])
    if q["minimum"] or (filters and not (one_season and q["group_by"] == "player")):
        return True, "matches expected intent (registry ID checked)"
    direct = client.get("/players/" + quote(player["player_id"], safe=""))
    if direct.status_code != 200:
        return False, "player profile cross-check unavailable"
    profile = direct.json()[q["discipline"]]
    seasons = profile["seasons"]
    if q["group_by"] == "player_season":
        nonnull = [r for r in seasons if r.get(q["sort_by"]) is not None]
        nulls = [r for r in seasons if r.get(q["sort_by"]) is None]
        # SQL orders tied values by season ascending, then undefined values last.
        nonnull.sort(key=lambda r: r["season"])
        nonnull.sort(key=lambda r: r[q["sort_by"]], reverse=q["order"] == "desc")
        candidates = nonnull + sorted(nulls, key=lambda r: r["season"])
    elif one_season:
        candidates = [r for r in seasons if r["season"] == filters["season_from"]]
    else:
        candidates = [profile["career"]] if profile["career"] is not None else []
    def comparable(items):
        excluded = {"rank"} if q["group_by"] == "player_season" else {"rank", "season"}
        return [{k: v for k, v in row.items() if k not in excluded} for row in items]
    expected = candidates[:q["limit"]]
    if comparable(expected) != comparable(rows) or len(candidates) != result["total"]:
        return False, "player profile statistics cross-check failed"
    return True, "matches expected intent and player profile"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=["extended", "regression"], default="extended")
    parser.add_argument("--case", action="append", choices=[c.id for c in (*CASES, *EXTENDED_CASES)],
                        help="Run a specific case; repeat --case for several cases")
    parser.add_argument("--skip-case", action="append", choices=[c.id for c in (*CASES, *EXTENDED_CASES)],
                        help="Skip already verified cases from the selected suite; repeat as needed")
    args = parser.parse_args()
    if args.case and args.skip_case:
        parser.error("--case and --skip-case cannot be combined")
    cases = EXTENDED_CASES if args.suite == "extended" else CASES
    if args.case:
        by_id = {c.id: c for c in (*CASES, *EXTENDED_CASES)}
        cases = tuple(by_id[i] for i in dict.fromkeys(args.case))
    if args.skip_case:
        cases = tuple(c for c in cases if c.id not in args.skip_case)
    if not cases:
        parser.error("No evaluation cases selected")

    report = []
    with httpx.Client(base_url=BASE, timeout=40, trust_env=False) as client:
        status = client.get("/assistant/status")
        status.raise_for_status()
        if not status.json()["enabled"]:
            raise SystemExit("Start the local API with AI enabled in Terminal 1.")
        print(f"LAB ANALYST | {len(cases)} evaluation cases | at most one provider call per case", flush=True)
        for i, case in enumerate(cases):
            if i:
                time.sleep(INTERVAL)
            print(f"\n[{i+1}/{len(cases)}] {case.question}", flush=True)
            started = time.monotonic()
            response = client.post("/assistant/query", json={"question": case.question})
            result = response.json()
            if response.status_code != 200:
                print(f"HTTP {response.status_code}: {result.get('message', result.get('detail'))}")
                diagnostic = {k: result[k] for k in ("reason", "provider_http_status", "provider_code", "tool_diagnostic") if k in result}
                if diagnostic:
                    print("Safe diagnostic:", json.dumps(diagnostic), flush=True)
                report.append({"id": case.id, "passed": False, "detail": f"HTTP {response.status_code}", **diagnostic})
                print("Stopping on API/provider/validation failure to conserve allowance.", flush=True)
                break
            ok, detail = assess(case, result)
            p = result.get("presentation", {})
            if not p.get("takeaway") or p.get("identity") != IDENTITY:
                ok, detail = False, "missing presentation"
            if ok and result.get("action") == "rankings":
                # Verify that the actual rows match the ordinary deterministic API.
                direct = client.post("/stats/query", json=result["query"])
                if direct.status_code != 200 or direct.json().get("rows") != result["rows"] or direct.json().get("total") != result["total"]:
                    ok, detail = False, "stats engine cross-check failed"
            if ok and result.get("action") == "player_stats":
                ok, detail = check_player_response(client, result)
            source = result.get("plan_source", "unspecified")
            print(f"{'PASS' if ok else 'FAIL'} | {detail} | {time.monotonic()-started:.2f}s | cache {response.headers.get('X-Cache', 'none')} | source {source}")
            print(p.get("takeaway", result.get("message", "")))
            if not ok and "query" in result:
                print("Applied query:", json.dumps(result["query"], ensure_ascii=False))
            report.append({"id": case.id, "passed": ok, "detail": detail, "status": result.get("status"),
                           "query": result.get("query"), "reason": result.get("reason"), "source": source})
        print("\nEvaluation:", json.dumps(report, indent=2))
        passed = sum(r["passed"] for r in report)
        print(f"Intent and response checks: {passed}/{len(report)} attempted; {len(cases)-len(report)} not run.")
        local = [r for r in report if r.get("source") == "local_guard"]
        if local:
            print(f"Local deterministic scope/operation checks: {sum(r['passed'] for r in local)}/{len(local)} passed (zero provider calls).")
        direct = [r for r in report if r.get("source") == "local_query"]
        if direct:
            print(f"Local deterministic player queries: {sum(r['passed'] for r in direct)}/{len(direct)} passed (zero provider calls).")
        model = [r for r in report if r.get("source") in {"model", "model_guard"}]
        if model:
            print(f"Model-routed response checks: {sum(r['passed'] for r in model)}/{len(model)} passed.")
        return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
