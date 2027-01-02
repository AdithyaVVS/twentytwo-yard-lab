"""Measure representative real API requests against the running local dataset.
Run: python -m scripts.benchmark_api --repeats 5
This is a serial smoke benchmark, not a load test or production latency claim.
"""
import argparse
import csv
import json
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

QUERIES = [
    ("Batting career", {"discipline": "batting", "limit": 20}),
    ("Bowling career", {"discipline": "bowling", "limit": 20}),
    ("Successful chases", {"discipline": "batting", "filters": {"innings": 2, "results": ["won"]},
                           "minimum": {"runs": 1000}, "sort_by": "strike_rate"}),
    ("Batting season leaders", {"discipline": "batting", "group_by": "player_season",
                                "minimum": {"runs": 300}, "sort_by": "average"}),
]


def request(base, body):
    req = Request(base.rstrip("/") + "/stats/query",
                  data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    start = perf_counter()
    with urlopen(req, timeout=70) as response:
        payload = json.load(response)
        elapsed = (perf_counter()-start)*1000
        return payload, elapsed, response.headers.get("X-Cache", "UNKNOWN")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--repeats", type=int, default=5, choices=range(2, 11))
    parser.add_argument("--output", type=Path, default=Path("benchmark_results.csv"))
    args = parser.parse_args()
    out = []
    print("Serial API benchmark; actual elapsed time includes HTTP, JSON and database on misses.")
    print("Restart API first to observe cold-cache MISS results. HIT means no DB connection.")
    try:
        for label, body in QUERIES:
            original = None
            for i in range(1,args.repeats+1):
                result, ms, cache = request(args.base_url, body)
                if original is None:
                    original = result
                elif result != original:
                    raise RuntimeError(f"{label}: repeated result changed")
                out.append({"query": label, "attempt": i, "cache": cache, "ms": round(ms,2),
                            "qualifying_rows": result["total"]})
            runs = [r for r in out if r["query"] == label]
            hits = [r["ms"] for r in runs if r["cache"] == "HIT"]
            misses = [r["ms"] for r in runs if r["cache"] == "MISS"]
            print(f"{label:25} first={runs[0]['ms']:9.2f} ms ({runs[0]['cache']}) | "
                  f"median HIT={f'{median(hits):.2f} ms' if hits else 'n/a'} | "
                  f"median MISS={f'{median(misses):.2f} ms' if misses else 'n/a'} | rows={original['total']}")
    except (HTTPError, URLError) as e:
        raise SystemExit(f"Benchmark stopped: {e}. Ensure the local API is running and the dataset is loaded.")
    with args.output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["query","attempt","cache","ms","qualifying_rows"])
        writer.writeheader()
        writer.writerows(out)
    print(f"Saved {len(out)} measurements to {args.output}; repeated results matched exactly.")

if __name__ == "__main__":
    main()
