"""Local-only demonstration of manually authored plans (NOT an LLM)."""
import json

import psycopg
from psycopg.conninfo import conninfo_to_dict

from api.main import build_meta
from assistant.contracts import AssistantRequest, Catalog
from assistant.service import answer_question
from pipeline.config import DATABASE_URL


EXAMPLES = (
    (
        "Who are the fastest successful IPL chasers with at least 1,000 runs?",
        {"action": "rankings", "query": {
            "discipline": "batting", "sort_by": "strike_rate", "order": "desc",
            "filters": {"innings": 2, "results": ["won"]},
            "minimum": {"runs": 1000}, "limit": 5,
        }},
    ),
    (
        "How did Virat Kohli bat in IPL 2016?",
        {"action": "player_stats", "player_name": "Virat Kohli", "query": {
            "discipline": "batting", "sort_by": "runs",
            "filters": {"season_from": 2016, "season_to": 2016}, "limit": 10,
        }},
    ),
    (
        "Who is the best IPL finisher?",
        {"action": "clarify", "reason": "ambiguous_metric"},
    ),
    (
        "What does bowling economy mean?",
        {"action": "metric_definition", "discipline": "bowling", "metric": "economy"},
    ),
    (
        "Who has the most Test runs?",
        {"action": "unsupported", "reason": "other_format"},
    ),
)


class FixedPlanner:
    """The example mapping is fixed; this is not natural-language interpretation."""
    def __init__(self, example_plan):
        self.example_plan = example_plan

    def plan(self, question, catalog):
        return json.dumps(self.example_plan)


def main():
    params = conninfo_to_dict(DATABASE_URL)
    if (params.get("host") != "127.0.0.1" or str(params.get("port")) != "5433"
            or params.get("dbname") != "ipl" or params.get("hostaddr")
            or params.get("service")):
        raise SystemExit("Demo is local-only. Use the Docker database on 127.0.0.1:5433/ipl.")

    print("FIXED-PLAN ASSISTANT DEMO (no LLM or API key)")

    with psycopg.connect(DATABASE_URL, connect_timeout=5,
                         options="-c statement_timeout=5000") as conn:
        conn.read_only = True
        catalog = Catalog.from_meta(build_meta(conn))
        print(f"Coverage: {catalog.coverage.first_season}-{catalog.coverage.last_season}")

        for question, example_plan in EXAMPLES:
            result = answer_question(AssistantRequest(question=question), FixedPlanner(example_plan),
                                     catalog, conn)
            print(f"\nQuestion: {question}\nStatus: {result['status']}")
            if result["status"] != "ok":
                print(result["message"])
            elif result["action"] == "metric_definition":
                print(result["definition"])
            else:
                print(f"Qualifying rows: {result['total']}")
                if "player" in result:
                    print(f"Resolved player: {result['player']['name']}")
                for row in result["rows"]:
                    print(f"{row['rank']}. {row['player']}: {row['runs']} runs, "
                          f"average {row['average']}, SR {row['strike_rate']}")


if __name__ == "__main__":
    main()
