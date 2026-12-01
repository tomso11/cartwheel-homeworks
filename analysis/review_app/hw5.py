"""Read and label one HW5 candidate conversation at a time."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from analysis.helpers._state import append_jsonl, read_jsonl
from analysis.helpers.normalization import normalize_trace

ROOT = Path(__file__).resolve().parents[2]
EXPORT = ROOT / "traces/support_traces.json"
LABELS = ROOT / "analysis/state/hw5_labels/missed_available_record.jsonl"
MODE = "missed_available_record"


def _development_judge(trace_id: str) -> dict[str, Any] | None:
    """Expose only development predictions for human disagreement review."""
    splits_path = ROOT / "analysis/state/splits.json"
    if not splits_path.exists():
        return None
    splits = json.loads(splits_path.read_text())
    if trace_id not in splits.get(MODE, {}).get("dev", []):
        return None
    judges_dir = ROOT / "analysis/state/judges"
    for path in sorted(judges_dir.glob(f"{MODE}-v*.json"), reverse=True):
        judge = json.loads(path.read_text())
        prompt_hash = judge.get("prompt_hash")
        prediction = judge.get("predictions", {}).get(prompt_hash, {}).get(trace_id)
        if prediction is None:
            continue
        if judge.get("label_convention") != "pass_positive":
            prediction = 1 - int(prediction)
        return {
            "judge_id": judge["judge_id"],
            "result": "Pass" if int(prediction) == 1 else "Fail",
            "critique": judge.get("critiques", {}).get(prompt_hash, {}).get(trace_id, ""),
        }
    return None


def candidate(trace_id: str) -> dict[str, Any]:
    raw = json.loads(EXPORT.read_text())["traces"]
    traces = [normalize_trace(trace) for trace in raw]
    supplement = ROOT / "analysis/state/hw5_trace_source_supplement.json"
    if supplement.exists():
        traces.extend(normalize_trace(trace) for trace in json.loads(supplement.read_text()))
    selected = next((trace for trace in traces if trace["trace_id"] == trace_id), None)
    if selected is None:
        raise ValueError("trace not found in the local export")
    session_id = selected.get("meta", {}).get("session_id") or trace_id
    conversation = sorted(
        (trace for trace in traces if (trace.get("meta", {}).get("session_id") or trace["trace_id"]) == session_id),
        key=lambda trace: (trace.get("timestamp") or "", trace["trace_id"]),
    )
    labels = {row["trace_id"]: row for row in read_jsonl(LABELS)}
    scenario_id = selected.get("meta", {}).get("scenario_id")
    catalog: list[dict[str, Any]] = []
    reference_order: dict[str, Any] | None = None
    if scenario_id:
        scenarios = (read_jsonl(ROOT / "scenarios/support_scenarios.jsonl")
                     + read_jsonl(ROOT / "scenarios/pilot_scenarios.jsonl"))
        scenario = next((row for row in scenarios if row["id"] == scenario_id), None)
        grounding = (scenario or {}).get("grounding", {})
        product = grounding.get("product") or {}
        store = grounding.get("store") or {}
        if product.get("title") and store.get("id"):
            with sqlite3.connect(f"file:{ROOT / 'data/cartwheel.db'}?mode=ro", uri=True) as db:
                db.row_factory = sqlite3.Row
                catalog = [dict(row) for row in db.execute(
                    "SELECT id AS product_id, title, price_cents / 100.0 AS price_usd "
                    "FROM products WHERE store_id = ? AND lower(title) = lower(?) "
                    "AND price_cents > 0 ORDER BY price_cents, id",
                    (store["id"], product["title"]),
                )]
        order = grounding.get("order") or {}
        if order.get("id") and grounding.get("authorization", {}).get("can_view_order"):
            reference_order = {
                "order_id": order["id"], "product_title": product.get("title"),
                "store_name": store.get("name"), "ordered_at": order.get("ordered_at"),
                "delivered_at": order.get("delivered_at"), "status": order.get("status"),
                "caller_can_view": True,
            }
    return {
        "mode": MODE,
        "selected_trace_id": trace_id,
        "session_id": session_id,
        "scenario_id": scenario_id,
        "turns": [
            {"trace_id": trace["trace_id"], "timestamp": trace.get("timestamp"),
             "trace": trace.get("trace", []), "permalink": trace.get("permalink")}
            for trace in conversation
        ],
        "catalog": catalog,
        "catalog_note": "Current valid catalog rows for this scenario's item; compare with the historical tool results.",
        "reference_order": reference_order,
        "label": labels.get(trace_id),
        "development_judge": _development_judge(trace_id),
        "other_labeled_turns": [trace["trace_id"] for trace in conversation
                                if trace["trace_id"] != trace_id and trace["trace_id"] in labels],
    }


def save_label(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict) or not isinstance(data.get("trace_id"), str):
        raise ValueError("trace_id is required")
    if type(data.get("label")) is not int or data["label"] not in (0, 1):
        raise ValueError("label must be 1 for Pass or 0 for Fail")
    evidence = data.get("evidence")
    if not isinstance(evidence, str) or not evidence.strip():
        raise ValueError("write a short evidence note")
    view = candidate(data["trace_id"])
    if view["other_labeled_turns"]:
        raise ValueError("another turn in this conversation already has an HW5 label")
    current = view["label"]
    if current and current["label"] == data["label"] and current.get("evidence") == evidence.strip():
        return current
    record = {
        "trace_id": data["trace_id"], "label": data["label"],
        "source": "human_hw5_reviewer", "evidence": evidence.strip(),
        "ts": datetime.now(timezone.utc).isoformat(), "label_id": str(uuid4()),
        "session_id": view["session_id"],
    }
    append_jsonl(LABELS, record)
    return record
