"""Local-only actual Groq demo and ten-case intent evaluation."""
import argparse
import json
import time

import psycopg
from psycopg.conninfo import conninfo_to_dict

from api.main import build_assistant_catalog
from assistant.contracts import AssistantRequest, Catalog
from assistant.evaluation import CASES, assess
from assistant.intent_checks import check_intent, preflight_intent, simple_player_plan
from assistant.groq_planner import DEFAULT_MODEL, MODELS, GroqPlanner
from assistant.service import PlannerUnavailable, execute_raw_plan
from pipeline.config import DATABASE_URL

# A deliberately conservative pace for the owner's 8K TPM account.
INTERVAL_SECONDS = 35


def connection():
    conn = psycopg.connect(DATABASE_URL, connect_timeout=5,
                           options="-c statement_timeout=5000")
    conn.read_only = True
    return conn


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--question", help="One question (one billable-quota API request)")
    mode.add_argument("--evaluate", action="store_true", help="Ten requests, paced; stop on provider failure")
    parser.add_argument("--model", choices=sorted(MODELS), default=DEFAULT_MODEL)
    args = parser.parse_args()
    params = conninfo_to_dict(DATABASE_URL)
    if (params.get("host") != "127.0.0.1" or str(params.get("port")) != "5433"
            or params.get("dbname") != "ipl" or params.get("hostaddr")
            or params.get("service")):
        raise SystemExit("Local-only: use Docker at 127.0.0.1:5433/ipl.")
    try:
        planner = GroqPlanner(model=args.model)
    except PlannerUnavailable as exc:
        raise SystemExit(str(exc)) from None
    with connection() as conn:
        catalog = build_assistant_catalog(conn)
    print(f"LIVE GROQ PLANNER | {planner.model} | IPL {catalog.coverage.first_season}-{catalog.coverage.last_season}")
    print("Only the question and catalog go to Groq; statistics come from PostgreSQL.", flush=True)

    def run(question):
        request = AssistantRequest(question=question)
        print(f"\nQuestion: {request.question}", flush=True)
        started = time.monotonic()
        early = preflight_intent(request.question, catalog)
        if early is not None:
            print(f"Local guard (no provider call): {early['message']}")
            return early
        raw = simple_player_plan(request.question, catalog)
        if raw is not None:
            print("Local profile query (no provider call)", flush=True)
        else:
            try:
                raw = planner.plan(request.question, catalog)
            except PlannerUnavailable as exc:
                # Adapter errors are controlled messages and contain no response bodies.
                print(f"Provider unavailable: {exc}", flush=True)
                return None
        # No DB connection was held while waiting for the model.
        with connection() as conn:
            result = check_intent(request.question, raw, catalog) or execute_raw_plan(raw, catalog, conn)
        print(f"Elapsed: {time.monotonic() - started:.2f}s | Status: {result['status']}")
        if "query" in result:
            print("Applied query:", json.dumps(result["query"], ensure_ascii=False))
            print("Qualifying rows:", result["total"])
            if "player" in result:
                print("Resolved player:", result["player"]["name"])
            for row in result["rows"]:
                label = row["player"] + (f" ({row['season']})" if "season" in row else "")
                metric = result["query"]["sort_by"]
                keys = ("runs", "average", "strike_rate") if result["query"]["discipline"] == "batting" else ("wickets", "average", "economy", "strike_rate")
                values = ", ".join(f"{k}={row[k]}" for k in dict.fromkeys((*keys, metric)))
                print(f"{row['rank']}. {label}: {values}")
        else:
            print(result.get("definition") or result.get("message"))
        return result

    if args.question:
        result = run(args.question)
        return 1 if result is None or result["status"] == "invalid_plan" else 0
    passed = attempted = 0
    report = []
    for i, case in enumerate(CASES):
        if i:
            print(f"Waiting {INTERVAL_SECONDS}s between provider calls...", flush=True)
            time.sleep(INTERVAL_SECONDS)
        result = run(case.question)
        attempted += 1
        if result is None:
            report.append({"id": case.id, "passed": False, "detail": "provider unavailable"})
            break
        ok, detail = assess(case, result)
        passed += int(ok)
        report.append({"id": case.id, "passed": ok, "detail": detail,
                       "status": result["status"], "query": result.get("query"),
                       "reason": result.get("reason")})
        print("PASS" if ok else "FAIL", "-", detail, flush=True)
        if result["status"] == "invalid_plan":
            print("Stopping on structural failure; investigate before spending more quota.", flush=True)
            break
    # Report to stdout only; no user data, keys or model raw output written to disk.
    print("\nEvaluation:", json.dumps(report, indent=2))
    print(f"Intent accuracy: {passed}/{attempted} attempted; {len(CASES)-attempted} not run.")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
