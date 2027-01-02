"""One live, local assistant request; then a cache hit and deterministic cross-check."""
import json
import httpx

BASE = "http://127.0.0.1:8000"
QUESTION = {"question": "Top 5 IPL batters by strike rate in successful chases, minimum 1000 runs in those chases."}


def call(client, path, body=None):
    response = client.get(path) if body is None else client.post(path, json=body)
    if response.status_code != 200:
        raise SystemExit(f"{path}: HTTP {response.status_code} | {response.text}")
    return response


def main():
    with httpx.Client(base_url=BASE, timeout=40, trust_env=False) as client:
        status = call(client, "/assistant/status").json()
        print("Assistant status:", status)
        if not status["enabled"]:
            raise SystemExit("Enable the assistant in Terminal 1 before running this smoke test.")
        first = call(client, "/assistant/query", QUESTION)
        result = first.json()
        print("First response:", result["status"], "| X-Cache:", first.headers.get("X-Cache"))
        if result["status"] != "ok" or result.get("action") != "rankings":
            raise SystemExit(f"Unexpected assistant result: {result}")
        expected_query = {"discipline": "batting", "group_by": "player",
                          "filters": {"innings": 2, "results": ["won"]},
                          "minimum": {"runs": 1000}, "sort_by": "strike_rate",
                          "order": "desc", "limit": 5, "offset": 0}
        if result["query"] != expected_query:
            raise SystemExit(f"Unexpected query intent: {result['query']}")
        presentation = result.get("presentation", {})
        if presentation.get("identity") != "The Lab Analyst" or not presentation.get("takeaway"):
            raise SystemExit("Assistant presentation layer is missing.")
        print("\n" + presentation["identity"] + ": " + presentation["takeaway"])
        for observation in presentation["observations"]:
            print("Worth noting:", observation)
        for context in presentation["context"]:
            print("Context:", context)
        for suggestion in presentation["suggestions"]:
            print("Explore further:", suggestion["question"])
        print("Applied query:", json.dumps(result["query"]))
        print("Qualifying rows:", result["total"])
        for row in result["rows"]:
            print(f"{row['rank']}. {row['player']}: {row['runs']} runs, SR {row['strike_rate']}")
        repeated = call(client, "/assistant/query", QUESTION)
        if repeated.headers.get("X-Cache") != "HIT" or repeated.json() != result:
            raise SystemExit("Repeated question was not an identical cache hit.")
        print("Repeated question: HIT (no additional Groq call)")
        explorer = call(client, "/stats/query", result["query"]).json()
        if explorer["rows"] != result["rows"] or explorer["total"] != result["total"]:
            raise SystemExit("Assistant and Stats Explorer results differ.")
        print("Cross-check: identical to Stats Explorer")
        print("Health:", call(client, "/health/ready").json())
        print("ASSISTANT API SMOKE TEST PASSED")


if __name__ == "__main__":
    main()
