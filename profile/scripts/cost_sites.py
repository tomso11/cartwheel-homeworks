"""Rebuild the HW9 call-site cost inventory from saved, offline records.

Blank token/cost cells mean the source did not record a usable value. HW5
token counts are estimates from the saved text, never presented as API usage.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import tiktoken

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "profile/results/costs.csv"
FIELDS = ("cost_category", "call_site", "purpose", "model", "calls",
          "input_tokens", "output_tokens", "cost_usd")
ENCODING = tiktoken.get_encoding("cl100k_base")


def tokens(text: str) -> int:
    return len(ENCODING.encode(text))


def main() -> None:
    rows = []
    archive = json.loads((ROOT / "traces/support_traces.json").read_text())
    generations = [ob for trace in archive["traces"]
                   for ob in trace.get("observations", [])
                   if ob.get("type") == "GENERATION"]
    models = {ob.get("model") for ob in generations}
    if len(models) != 1:
        raise ValueError(f"expected one archived customer model, found {models}")
    usable = [ob for ob in generations if
              (ob.get("promptTokens") or ob.get("completionTokens"))]
    if usable:
        raise ValueError("archive now has usage; update this script to total it")
    match_path = ROOT / "profile/results/hw3-openrouter-matches.csv"
    with match_path.open(newline="", encoding="utf-8") as file:
        matches = list(csv.DictReader(file))
    if len(matches) != len(generations) or len({row["langfuse_observation_id"] for row in matches}) != len(generations):
        raise ValueError("OpenRouter match table does not cover the HW3 generations exactly once")
    rows.append(dict(zip(FIELDS, (
        "customer_conversation", "server/app.py:201",
        "HW3 customer generations matched to OpenRouter logs by model and timestamp within 2 seconds; provider-reported tokens and billed cost; one extra same-model log excluded",
        next(iter(models)), len(matches),
        sum(int(row["input_tokens"]) for row in matches),
        sum(int(row["output_tokens"]) for row in matches),
        f"{sum(float(row['cost_usd']) for row in matches):.6f}"), strict=True)))

    result_path = ROOT / "optimize/results/development-hw9-baseline-openrouter_mistralai_ministral-3b-2512-20261203-214018.json"
    result = json.loads(result_path.read_text())
    if result["candidate"] != "hw9-baseline" or result["split"] != "development":
        raise ValueError("expected the fresh HW9 development baseline")
    rows.append(dict(zip(FIELDS, (
        "customer_conversation", "replay/rollout.py:210",
        f"Fresh HW9 development baseline; API token totals across {result['evaluated_case_runs']} evaluated case runs; model-call count was not saved",
        result["model"], "", result["input_tokens"], result["output_tokens"],
        f"{result['cost_usd']:.6f}"), strict=True)))

    source = {item["trace_id"]: item for item in
              json.loads((ROOT / "analysis/state/hw5_trace_inputs.json").read_text())}
    total_calls = total_input = total_output = 0
    for path in sorted((ROOT / "analysis/state/judges").glob("missed_available_record-v*.json")):
        judge = json.loads(path.read_text())
        if judge["model"] != "openrouter/openai/gpt-4o-mini":
            raise ValueError(f"unexpected HW5 judge model in {path}")
        predictions = judge["predictions"][judge["prompt_hash"]]
        critiques = judge["critiques"][judge["prompt_hash"]]
        for trace_id in predictions:
            trace = source.get(trace_id)
            if trace is None or trace_id not in critiques:
                raise ValueError(f"missing saved judge input or critique for {trace_id}")
            # Approximate the DocETL wrapper and message serialization. Its
            # actual model usage was not retained by the HW5 judge records.
            prompt = (judge["prompt_text"] + "\n\n--- Trace to evaluate ---\n"
                      + json.dumps(trace["trace"], ensure_ascii=False)
                      + "\n\nFirst write a critique of the trace against the criterion. "
                        "Use specific evidence from the provided trace. Then return result "
                        "as exactly Pass when the named failure is absent, or Fail when present.")
            total_input += tokens(prompt)
            total_output += tokens(critiques[trace_id]) + tokens("Pass") + 8
            total_calls += 1
    # OpenRouter's published GPT-4o-mini rates, $0.15/M input and $0.60/M
    # output. This is an estimate: actual routing, cache, and DocETL overhead
    # were not saved. See https://openrouter.ai/openai/gpt-4o-mini
    estimated_cost = (total_input * 0.15 + total_output * 0.60) / 1_000_000
    rows.append(dict(zip(FIELDS, (
        "judge", "analysis/helpers/scale.py:232",
        "HW5 missed_available_record v0-v6; input/output tokens estimated with cl100k_base from saved text; cost estimated at OpenRouter GPT-4o-mini list rates, excludes cache and wrapper overhead",
        "openrouter/openai/gpt-4o-mini", total_calls, total_input,
        total_output, f"{estimated_cost:.6f}"), strict=True)))

    before = json.loads((ROOT / "monitoring/results/before.json").read_text())
    after = json.loads((ROOT / "monitoring/results/after.json").read_text())
    monitor_calls = before["judge_calls"] + after["judge_calls"]
    rows.append(dict(zip(FIELDS, (
        "judge", "monitoring/run_judges.py:96",
        "HW7 before+after; token counts unavailable; $0.0205 aggregate provider usage reported in monitoring/README.md, allocated to this call site",
        "openrouter/openai/gpt-4o-mini", monitor_calls, "", "", "0.020500"), strict=True)))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Saved {len(rows)} call-site rows to {OUT}")


if __name__ == "__main__":
    main()
