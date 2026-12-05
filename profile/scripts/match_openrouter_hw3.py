"""Match HW3 Langfuse generations to a user-exported OpenRouter logs CSV.

The OpenRouter export stays outside the repository. The output keeps only
call identifiers, timestamps, model, usage, cost, and matching distance.
"""

from __future__ import annotations

import argparse
import bisect
import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "profile/results/hw3-openrouter-matches.csv"
MODEL = "mistralai/ministral-3b-2512"
FIELDS = ("trace_id", "langfuse_observation_id", "openrouter_generation_id",
          "langfuse_started_at_utc", "openrouter_created_at_utc", "time_delta_ms",
          "model", "input_tokens", "cached_input_tokens", "output_tokens", "cost_usd")


def timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=timezone.utc)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("openrouter_csv", type=Path)
    args = parser.parse_args()
    archive = json.loads((ROOT / "traces/support_traces.json").read_text())
    observations = [(trace["id"], ob) for trace in archive["traces"]
                    for ob in trace.get("observations", []) if ob.get("type") == "GENERATION"]
    if len(observations) != 975 or {ob.get("model") for _, ob in observations} != {"openrouter/" + MODEL}:
        raise ValueError("HW3 trace set differs from the reviewed 975 Ministral generations")

    with args.openrouter_csv.open(newline="", encoding="utf-8") as file:
        logs = [row for row in csv.DictReader(file) if row["model_permaslug"] == MODEL]
    if len(logs) != 976:
        raise ValueError(f"expected 976 Ministral log rows in the reviewed export, got {len(logs)}")
    ordered = sorted((timestamp(row["created_at"]), index) for index, row in enumerate(logs))
    times = [item[0] for item in ordered]
    candidates = []
    for oi, (_, observation) in enumerate(observations):
        start = timestamp(observation["startTime"])
        left = bisect.bisect_left(times, start - timedelta(seconds=2))
        right = bisect.bisect_right(times, start + timedelta(seconds=2))
        for position in range(left, right):
            li = ordered[position][1]
            delta = abs((times[position] - start).total_seconds())
            candidates.append((delta, oi, li))
    candidates.sort()
    matched: dict[int, tuple[int, float]] = {}
    used_logs: set[int] = set()
    for delta, oi, li in candidates:
        if oi not in matched and li not in used_logs:
            matched[oi] = (li, delta)
            used_logs.add(li)
    if len(matched) != len(observations) or len(logs) - len(used_logs) != 1:
        raise ValueError("could not make a unique match for every HW3 generation")

    rows = []
    for oi, (trace_id, observation) in enumerate(observations):
        li, delta = matched[oi]
        log = logs[li]
        rows.append(dict(zip(FIELDS, (
            trace_id, observation["id"], log["generation_id"], observation["startTime"],
            log["created_at"] + "Z", round(delta * 1000), MODEL,
            int(log["tokens_prompt"]), int(log["tokens_cached"] or 0),
            int(log["tokens_completion"]), log["cost_total"]), strict=True)))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    extra = [logs[index] for index in range(len(logs)) if index not in used_logs][0]
    print(f"Matched {len(rows)} Langfuse generations to OpenRouter logs; max gap {max(x[1] for x in matched.values()):.3f}s")
    print(f"One extra Ministral log was excluded at {extra['created_at']}Z")
    print(f"Saved {OUTPUT}")


if __name__ == "__main__":
    main()
