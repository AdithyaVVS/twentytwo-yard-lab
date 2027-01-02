"""Synchronise the static website glossary with the deterministic API definitions."""
import argparse
import json
from pathlib import Path
from query.metrics import METRICS

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    path = Path(__file__).resolve().parents[1] / "frontend/src/content/metric-definitions.json"
    data = {discipline: {key: meaning for key, (_, meaning) in metrics.items()}
            for discipline, metrics in METRICS.items()}
    # Compare semantics, not line endings.
    if args.check:
        if not path.exists() or json.loads(path.read_text(encoding="utf-8")) != data:
            raise SystemExit("Static glossary is out of sync. Run python -m scripts.export_metrics.")
        print("Glossary matches the API metric definitions.")
    else:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        print("Glossary written.")

if __name__ == "__main__":
    main()
