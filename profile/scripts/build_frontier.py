"""Build the HW9 score/cost frontier from saved development runs only."""

from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "optimize/results"
OUTPUT = ROOT / "profile/results/frontier.csv"
CANDIDATES = (
    "final",
    "hw9-baseline",
    "fewer-tokens-1", "fewer-tokens-2", "fewer-tokens-3",
    "cache-before-1", "cache-before-2", "cache-before-3",
    "cache-after-1", "cache-after-2", "cache-after-3",
)
FIELDS = (
    "candidate", "model", "development_score", "write_pass_5",
    "cost_per_100_conversations_usd", "median_latency_seconds", "frontier_status",
)


def load_runs() -> list[dict]:
    found: dict[str, list[dict]] = {name: [] for name in CANDIDATES}
    for path in RESULTS.glob("development-*.json"):
        result = json.loads(path.read_text())
        candidate = result.get("candidate")
        if candidate in found:
            if result.get("split") != "development" or result.get("case_count") != 6:
                raise ValueError(f"not a comparable development result: {path}")
            result["_path"] = str(path)
            found[candidate].append(result)
    for candidate, runs in found.items():
        if len(runs) != 1:
            raise ValueError(f"expected exactly one result for {candidate}; found {len(runs)}")
    rows = [found[candidate][0] for candidate in CANDIDATES]
    case_ids = {tuple(case["case_id"] for case in result["cases"]) for result in rows}
    if len(case_ids) != 1 or any(result["evaluated_case_runs"] != 10 for result in rows):
        raise ValueError("frontier runs must use the same six cases and ten attempts")
    return rows


def dominated(run: dict, others: list[dict]) -> bool:
    score = run["score"]
    cost = run["cost_per_100_conversations_usd"]
    return any(
        other is not run
        and other["score"] >= score
        and other["cost_per_100_conversations_usd"] <= cost
        and (other["score"] > score or other["cost_per_100_conversations_usd"] < cost)
        for other in others
    )


def main() -> None:
    runs = load_runs()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=FIELDS)
        writer.writeheader()
        for result in runs:
            writer.writerow({
                "candidate": result["candidate"],
                "model": result["model"],
                "development_score": result["score"],
                "write_pass_5": result["write_pass_5"],
                "cost_per_100_conversations_usd": result["cost_per_100_conversations_usd"],
                "median_latency_seconds": result["median_latency_seconds"],
                "frontier_status": "dominated" if dominated(result, runs) else "frontier",
            })
    print(f"Saved {len(runs)} development runs to {OUTPUT}")


if __name__ == "__main__":
    main()
