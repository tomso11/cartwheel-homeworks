"""Check the frozen HW9 cascade threshold once on HW5 test labels."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "cascade/results"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text())


def main() -> None:
    output = RESULTS / "check.json"
    if output.exists():
        raise ValueError("one-time test check already exists; refusing to overwrite")
    selection = read_json(RESULTS / "selection.json")
    if not selection.get("threshold_frozen") or selection["split_used_for_selection"] != "dev":
        raise ValueError("a development threshold must be frozen before test")
    oracle = read_json(ROOT / "analysis/state/judges/missed_available_record-v0.json")
    proxy = read_json(RESULTS / f"proxy-test-{selection['proxy_model'].replace('/', '_')}.json")
    if (proxy["split"] != "test" or proxy["model"] != selection["proxy_model"]
            or proxy["prompt_hash"] != selection["proxy_prompt_hash"]
            or oracle["prompt_hash"] != selection["oracle_prompt_hash"]):
        raise ValueError("test model or prompts differ from the frozen selection")
    ids = read_json(ROOT / "analysis/state/splits.json")["missed_available_record"]["test"]
    records = proxy["records"]
    oracle_verdicts = oracle["predictions"][oracle["prompt_hash"]]
    labels = {row["trace_id"]: int(row["label"])
              for row in map(json.loads, (ROOT / "analysis/state/hw5_labels/missed_available_record.jsonl").read_text().splitlines())}
    if len(ids) != 48 or set(ids) != set(records) or set(ids) - (oracle_verdicts.keys() & labels.keys()):
        raise ValueError("test proxy, oracle, and human labels do not cover the same 48 examples")

    threshold = float(selection["threshold"])
    proxy_ids = {trace_id for trace_id in ids if records[trace_id]["confidence"] >= threshold}
    cascade = {trace_id: (int(records[trace_id]["result"] == "Pass")
                          if trace_id in proxy_ids else int(oracle_verdicts[trace_id]))
               for trace_id in ids}
    oracle_matches = sum(cascade[trace_id] == oracle_verdicts[trace_id] for trace_id in ids)
    human_matches = sum(cascade[trace_id] == labels[trace_id] for trace_id in ids)

    prices = read_json(ROOT / "optimize/config.json")["prices_per_million_tokens_usd"][proxy["model"]]
    proxy_cost = sum(record["input_tokens"] * prices["input"]
                     + record["output_tokens"] * prices["output"]
                     for record in records.values()) / 1_000_000
    with (ROOT / "profile/results/costs.csv").open(newline="") as source:
        matches = [row for row in csv.DictReader(source)
                   if row["cost_category"] == "judge" and row["call_site"] == "analysis/helpers/scale.py:232"]
    if len(matches) != 1:
        raise ValueError("expected one HW5 oracle cost estimate")
    oracle_unit_cost = float(matches[0]["cost_usd"]) / int(matches[0]["calls"])
    projected_cost = (proxy_cost + (len(ids) - len(proxy_ids)) * oracle_unit_cost) / len(ids) * 1000
    result = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "split": "test",
        "threshold": threshold,
        "minimum_agreement_with_oracle": selection["minimum_agreement_with_oracle"],
        "examples": len(ids),
        "agreement_with_oracle": oracle_matches / len(ids),
        "disagreements_with_oracle": len(ids) - oracle_matches,
        "agreement_with_human_labels": human_matches / len(ids),
        "proxy_share": len(proxy_ids) / len(ids),
        "proxy_verdicts": len(proxy_ids),
        "oracle_fallbacks": len(ids) - len(proxy_ids),
        "cost_per_1000_verdicts_usd": round(projected_cost, 6),
        "meets_minimum_agreement": oracle_matches / len(ids) >= selection["minimum_agreement_with_oracle"],
        "cost_method": "Proxy token usage at optimize/config.json list prices plus the HW5 aggregate estimated oracle cost per fallback; excludes cached-input discounts.",
    }
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
