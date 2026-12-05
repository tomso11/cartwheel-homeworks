"""Compare development-only cascade thresholds with the frozen HW5 oracle."""

from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "cascade/results"
MINIMUM_AGREEMENT = 0.95  # Set by the student before threshold calculations.
THRESHOLDS = (0.0, 0.90, 0.95, 0.96, 0.99, 1.0)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text())


def oracle_cost_per_verdict() -> float:
    """Use the saved HW5 list-price estimate; original judge usage was absent."""
    with (ROOT / "profile/results/costs.csv").open(newline="") as source:
        rows = csv.DictReader(source)
        matches = [row for row in rows if row["cost_category"] == "judge"
                   and row["call_site"] == "analysis/helpers/scale.py:232"]
    if len(matches) != 1 or not int(matches[0]["calls"]):
        raise ValueError("expected one HW5 judge cost estimate")
    return float(matches[0]["cost_usd"]) / int(matches[0]["calls"])


def main() -> None:
    if (RESULTS / "selection.json").exists():
        raise ValueError("threshold already frozen; refusing to recompute development selection")
    proxy = read_json(RESULTS / "proxy-dev-openrouter_mistralai_ministral-3b-2512.json")
    records = proxy["records"]
    oracle = read_json(ROOT / "analysis/state/judges/missed_available_record-v0.json")
    oracle_predictions = oracle["predictions"][oracle["prompt_hash"]]
    ids = read_json(ROOT / "analysis/state/splits.json")["missed_available_record"]["dev"]
    labels = {row["trace_id"]: int(row["label"])
              for row in map(json.loads, (ROOT / "analysis/state/hw5_labels/missed_available_record.jsonl").read_text().splitlines())}
    if proxy["split"] != "dev" or len(ids) != 48 or set(ids) - (records.keys() & oracle_predictions.keys() & labels.keys()):
        raise ValueError("development inputs, proxy predictions, oracle predictions, and labels must match")

    prices = read_json(ROOT / "optimize/config.json")["prices_per_million_tokens_usd"][proxy["model"]]
    proxy_cost = sum(record["input_tokens"] * prices["input"]
                     + record["output_tokens"] * prices["output"]
                     for record in records.values()) / 1_000_000
    oracle_unit_cost = oracle_cost_per_verdict()
    output_rows = []
    for threshold in THRESHOLDS:
        proxy_ids = {trace_id for trace_id in ids if records[trace_id]["confidence"] >= threshold}
        verdicts = {trace_id: (int(records[trace_id]["result"] == "Pass")
                               if trace_id in proxy_ids else int(oracle_predictions[trace_id]))
                    for trace_id in ids}
        agreement = sum(verdicts[trace_id] == oracle_predictions[trace_id] for trace_id in ids) / len(ids)
        human_agreement = sum(verdicts[trace_id] == labels[trace_id] for trace_id in ids) / len(ids)
        projected_cost = (proxy_cost + (len(ids) - len(proxy_ids)) * oracle_unit_cost) / len(ids) * 1000
        output_rows.append({
            "threshold": f"{threshold:.2f}",
            "agreement_with_oracle": f"{agreement:.6f}",
            "agreement_with_human_labels": f"{human_agreement:.6f}",
            "proxy_share": f"{len(proxy_ids) / len(ids):.6f}",
            "cost_per_1000_verdicts_usd": f"{projected_cost:.6f}",
        })

    RESULTS.mkdir(parents=True, exist_ok=True)
    with (RESULTS / "thresholds.csv").open("w", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=list(output_rows[0]))
        writer.writeheader()
        writer.writerows(output_rows)
    notes = {
        "split": "dev",
        "examples": len(ids),
        "minimum_agreement_with_oracle": MINIMUM_AGREEMENT,
        "eligible_thresholds": [float(row["threshold"]) for row in output_rows
                                if float(row["agreement_with_oracle"]) >= MINIMUM_AGREEMENT],
        "proxy_model": proxy["model"],
        "oracle_judge_id": oracle["judge_id"],
        "oracle_cost_per_verdict_usd_estimate": oracle_unit_cost,
        "cost_method": "Proxy token usage at optimize/config.json list prices plus the HW5 aggregate estimated oracle cost per fallback. Excludes cached-input discounts and the initial failed proxy response.",
        "threshold_frozen": False,
    }
    (RESULTS / "thresholds-notes.json").write_text(json.dumps(notes, indent=2) + "\n")
    print(json.dumps({"rows": output_rows, "notes": notes}, indent=2))


if __name__ == "__main__":
    main()
