"""Sample conversations, apply the frozen judge, and record monitoring results.

The HW3 baseline is recovered from the curated Langfuse export because its
original 250-scenario run resumed after a provider DNS interruption. The
archive keeps one successful message trace per scripted turn and excludes
earlier transport failures. This provenance is recorded in the output.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from analysis.helpers.normalization import normalize_trace
from monitoring.chart import prevalence_chart
from monitoring.correct import corrected_mode_prevalence
from monitoring.run_judges import judge_sample, judge_test_data, load_monitoring_judge
from monitoring.sample import DEFAULT_RISK_GROUPS, select_traces
from monitoring.write_scores import build_score_records, post_scores
from observability.instrument import load_env

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
CONFIG_PATH = HERE / "config.json"
SCENARIOS_PATH = ROOT / "scenarios" / "monitoring_scenarios.jsonl"
HISTORY_PATH = HERE / "history.jsonl"
RESULTS_DIR = HERE / "results"


def _time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("monitoring period times must include a timezone")
    return parsed.astimezone(timezone.utc)


def _scenario_map() -> dict[str, dict[str, Any]]:
    rows = [json.loads(line) for line in SCENARIOS_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    ids = [row["id"] for row in rows]
    if len(ids) != 50 or len(set(ids)) != 50:
        raise ValueError("the comparison needs exactly 50 unique saved scenarios")
    return {row["id"]: row for row in rows}


def _langfuse_window(start: datetime, end: datetime) -> list[dict[str, Any]]:
    from langfuse import get_client

    client = get_client()
    page = 1
    records: list[dict[str, Any]] = []
    try:
        while True:
            response = client.api.trace.list(
                from_timestamp=start, to_timestamp=end, page=page, limit=100
            )
            batch = list(response.data or [])
            for item in batch:
                metadata = item.metadata or {}
                attributes = metadata.get("attributes") or {}
                if not isinstance(attributes, dict) or not attributes.get("cartwheel.session_id"):
                    continue
                records.append(normalize_trace(client.api.trace.get(item.id)))
            if len(batch) < 100:
                break
            page += 1
    finally:
        client.shutdown()
    return records


def _period_traces(period: dict[str, Any], scenario_ids: set[str]) -> list[dict[str, Any]]:
    start, end = _time(period["from"]), _time(period["to"])
    if start >= end:
        raise ValueError("period start must precede its end")
    if period.get("source") == "hw3_export":
        archive = ROOT / period["archive_path"]
        raw = json.loads(archive.read_text(encoding="utf-8"))["traces"]
        traces = [
            normalize_trace(item)
            for item in raw
            if item.get("cartwheel_scenario_id") in scenario_ids
        ]
    elif period.get("source") == "langfuse":
        traces = [
            trace for trace in _langfuse_window(start, end)
            if trace["meta"].get("scenario_id") in scenario_ids
        ]
    else:
        raise ValueError("unknown period trace source")
    if any(not start <= _time(trace["timestamp"]) <= end for trace in traces):
        raise ValueError("a selected trace falls outside the period")
    return traces


def build_conversations(
    traces: list[dict[str, Any]],
    model: str,
    scenarios: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Join ordered message traces using observed scenario or session IDs."""
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for trace in traces:
        meta = trace.get("meta") or {}
        key = str(meta.get("scenario_id") if scenarios is not None else meta.get("session_id") or "")
        if not key or (scenarios is not None and key not in scenarios):
            continue
        groups[key].append(trace)

    if scenarios is not None and set(groups) != set(scenarios):
        missing = sorted(set(scenarios) - set(groups))
        raise ValueError(f"period is missing scenario IDs: {missing[:10]}")

    conversations: list[dict[str, Any]] = []
    for key in sorted(groups):
        group = sorted(groups[key], key=lambda t: (t.get("timestamp") or "", t["id"]))
        if scenarios is not None and len({t["meta"].get("session_id") for t in group}) != 1:
            raise ValueError(f"scenario {key} mixes sessions or retries")
        if any(not t.get("models") or any(observed != model for observed in t["models"]) for t in group):
            raise ValueError(f"conversation {key} contains a trace with a different or missing model")
        user_messages = [
            str(message.get("text", ""))
            for trace in group
            for message in trace["trace"]
            if message.get("role") == "user"
        ]
        if scenarios is not None:
            script = scenarios[key]
            expected = [script["opening_message"], *(script.get("followups") or [])]
            if len(user_messages) != len(expected) or any(
                message not in observed for message, observed in zip(expected, user_messages, strict=True)
            ):
                raise ValueError(f"scenario {key} has missing or mismatched turns")
        tools = [
            str(message["name"])
            for trace in group
            for message in trace["trace"]
            if message.get("role") == "tool_call" and message.get("name")
        ]
        text = "\n".join(trace["text"] for trace in group if trace.get("text"))
        if not text.strip():
            raise ValueError(f"conversation {key} has no judge text")
        conversations.append(
            {
                "id": group[-1]["id"],
                "scenario_id": key if scenarios is not None else None,
                "session_id": group[-1]["meta"].get("session_id"),
                "text": text,
                "tools": tools,
                "turn_count": len(user_messages),
                "trace_count": len(group),
            }
        )
    if scenarios is not None and len(conversations) != 50:
        raise ValueError("comparison period did not produce 50 conversations")
    return conversations


def _config() -> dict[str, Any]:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    judge = load_monitoring_judge(config["judge_id"])
    if judge["mode"] != config["judge_mode"]:
        raise ValueError("configured judge and failure mode differ")
    unknown = set(config["risk_groups"]) - set(DEFAULT_RISK_GROUPS)
    if unknown:
        raise ValueError(f"unknown risk groups: {sorted(unknown)}")
    if not 0 <= config["threshold"] <= 1:
        raise ValueError("threshold must be in [0, 1]")
    return config


def _save_history(record: dict[str, Any]) -> None:
    existing = []
    if HISTORY_PATH.exists():
        existing = [json.loads(line) for line in HISTORY_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    existing = [row for row in existing if row["period"] != record["period"]]
    existing.append(record)
    HISTORY_PATH.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in existing), encoding="utf-8")


def _save_chart(config: dict[str, Any]) -> None:
    if not HISTORY_PATH.exists():
        return
    history = {row["period"]: row for line in HISTORY_PATH.read_text(encoding="utf-8").splitlines() if line.strip() for row in [json.loads(line)]}
    if not {"before", "after"} <= history.keys():
        return
    points = [
        {"label": label, "corrected": history[label]["corrected_rate"], "ci_low": history[label]["ci_low"], "ci_high": history[label]["ci_high"]}
        for label in ("before", "after")
    ]
    (HERE / "prevalence.svg").write_text(prevalence_chart(points, config["threshold"], config["judge_mode"]), encoding="utf-8")


def _safe_label(label: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", label)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--period", choices=("before", "after"))
    source.add_argument("--last-hours", type=float)
    parser.add_argument("--dry-run", action="store_true", help="validate and count selections without judge calls or writes")
    parser.add_argument("--verdicts-file", type=Path, help="resume score writing from saved judge verdicts without model calls")
    args = parser.parse_args()
    load_env()
    config = _config()
    scenarios = None
    if args.period:
        scenarios = _scenario_map()
        period = next(p for p in config["periods"] if p["label"] == args.period)
        traces = _period_traces(period, set(scenarios))
        label = args.period
        source_name = period["source"]
    else:
        if args.last_hours <= 0:
            parser.error("--last-hours must be positive")
        end = datetime.now(timezone.utc)
        start = end - timedelta(hours=args.last_hours)
        traces = [
            trace for trace in _langfuse_window(start, end)
            if trace["meta"].get("session_id") and trace.get("models") == [config["model"]]
        ]
        label = f"last-{args.last_hours:g}h-{end:%Y%m%dT%H%M%SZ}"
        source_name = "langfuse"

    conversations = build_conversations(traces, config["model"], scenarios)
    if not conversations and args.last_hours is not None:
        print("0 eligible conversations; 0 judge calls")
        if not args.dry_run:
            _save_history({"period": label, "judge_id": config["judge_id"], "model": config["model"], "trace_count": 0, "conversation_count": 0, "random_count": 0, "risk_count": 0, "judge_calls": 0})
        return

    risk_groups = {name: DEFAULT_RISK_GROUPS[name] for name in config["risk_groups"]}
    plan = select_traces(conversations, config["random_rate"], risk_groups)
    risk_ids = {trace["id"] for group in plan["risk_groups"].values() for trace in group}
    print(f"{label}: {len(traces)} traces, {len(conversations)} conversations, {len(plan['random'])} random, {len(risk_ids)} risk, {len(plan['to_judge'])} judge calls")
    if args.dry_run:
        return

    if args.verdicts_file:
        predictions = json.loads(args.verdicts_file.read_text(encoding="utf-8"))
        expected_ids = {trace["id"] for trace in plan["to_judge"]}
        if set(predictions) != expected_ids or any(value not in (0, 1) for value in predictions.values()):
            raise ValueError("saved verdicts do not match the selected conversations")
    else:
        predictions = judge_sample(config["judge_id"], plan["to_judge"])
    random_verdicts = {trace["id"]: predictions[trace["id"]] for trace in plan["random"]}
    risk_verdicts = {trace["id"]: predictions[trace["id"]] for trace in plan["to_judge"] if trace["id"] in risk_ids}
    test_labels, test_predictions = judge_test_data(config["judge_id"])
    estimate = corrected_mode_prevalence(list(random_verdicts.values()), test_labels, test_predictions)
    scores = build_score_records(config["judge_mode"], random_verdicts, risk_verdicts, estimate, label)
    post_scores(scores)

    result = {
        "period": label,
        "source": source_name,
        "judge_id": config["judge_id"],
        "model": config["model"],
        "trace_count": len(traces),
        "conversation_count": len(conversations),
        "random_count": len(random_verdicts),
        "risk_count": len(risk_verdicts),
        "judge_calls": len(plan["to_judge"]),
        "risk_groups": {name: [trace["id"] for trace in group] for name, group in plan["risk_groups"].items()},
        "random_verdicts": random_verdicts,
        "risk_verdicts": risk_verdicts,
        "raw_rate": estimate["raw"],
        "corrected_rate": estimate["corrected"],
        "ci_low": estimate["ci_low"],
        "ci_high": estimate["ci_high"],
        "confidence": estimate["confidence"],
        "failure_sensitivity": estimate["failure_sensitivity"],
        "pass_specificity": estimate["pass_specificity"],
    }
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / f"{_safe_label(label)}.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _save_history({key: value for key, value in result.items() if key not in {"risk_groups", "random_verdicts", "risk_verdicts"}})
    _save_chart(config)
    print(f"{label}: raw={estimate['raw']:.4f}, corrected={estimate['corrected']:.4f}, interval={estimate['ci_low']:.4f}-{estimate['ci_high']:.4f}; wrote {len(scores)} Langfuse scores")


if __name__ == "__main__":
    main()
