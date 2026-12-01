"""Prepare the fixed HW5 evidence set and its stratified split.

Run from the repository root. The input export is created once so every prompt
version sees the same conversations and reference evidence.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

from agent.auth import AuthContext
from agent.tools import search_products
from analysis.helpers import freeze_judge, judge_alignment, register_judge, run_judge, split_labels
from analysis.helpers.normalization import normalize_trace

ROOT = Path(__file__).resolve().parents[1]
MODE = "missed_available_record"
LABELS = ROOT / "analysis/state/hw5_labels" / f"{MODE}.jsonl"
EXPORT = ROOT / "analysis/state/hw5_trace_inputs.json"
SUPPLEMENT = ROOT / "analysis/state/hw5_trace_source_supplement.json"
SPLITS = ROOT / "analysis/state/splits.json"
JUDGES = ROOT / "analysis/state/judges"
REPORTS = ROOT / "analysis/report"
JUDGE_MODEL = "openrouter/openai/gpt-4o-mini"
ALLOWED_ROLES = {"user", "assistant", "tool_call", "tool_result"}


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _current_labels() -> dict[str, dict[str, Any]]:
    return {row["trace_id"]: row for row in _jsonl(LABELS)}


def _scenario_index() -> dict[str, dict[str, Any]]:
    return {
        row["id"]: row
        for path in (ROOT / "scenarios/support_scenarios.jsonl", ROOT / "scenarios/pilot_scenarios.jsonl")
        for row in _jsonl(path)
    }


def _reference_evidence(scenario: dict[str, Any]) -> list[dict[str, Any]]:
    """Reproduce authorized read-only lookups; never expose scenario annotations."""
    ground = scenario.get("grounding") or {}
    caller = ground.get("caller") or {}
    product = ground.get("product") or {}
    store = ground.get("store") or {}
    order = ground.get("order") or {}
    messages: list[dict[str, Any]] = []
    if caller.get("id") is None or not caller.get("role"):
        return messages
    ctx = AuthContext(user_id=int(caller["id"]), role=caller["role"], store_id=caller.get("store_id"))
    if product.get("title") and store.get("name"):
        result = search_products(ctx, product["title"], store=store["name"], limit=25)
        messages.append({"role": "reference_tool_result", "name": "search_products",
                         "content": result, "note": "Unrestricted authorized catalog lookup after the agent run."})
    if order.get("id") is not None:
        allowed = (caller["role"] == "support"
                   or caller["role"] == "shopper" and order.get("user_id") == caller["id"]
                   or caller["role"] == "merchant" and order.get("store_id") == caller.get("store_id"))
        if allowed:
            # Use the scenario's at-run record snapshot so a later refund or
            # cancellation does not change the evidence for this conversation.
            content = {"ok": True, "order": {
                "order_id": order["id"], "product_id": order.get("product_id"),
                "product_title": product.get("title"), "store_name": store.get("name"),
                "ordered_at": order.get("ordered_at"),
                "shipped_at": order.get("shipped_at"),
                "delivered_at": order.get("delivered_at"),
                "status": order.get("status"),
            }}
        else:
            content = {"ok": False, "error": "permission_denied"}
        messages.append({"role": "reference_tool_result", "name": "get_order",
                         "content": content, "note": "Authorized order evidence at the time of the run; a candidate, not a confirmed match to the user's request."})
    return messages


def prepare_inputs() -> list[dict[str, Any]]:
    """Save one judge record per labeled conversation, without labels or notes."""
    if EXPORT.exists():
        return json.loads(EXPORT.read_text())
    labels = _current_labels()
    raw = json.loads((ROOT / "traces/support_traces.json").read_text())["traces"]
    traces = [normalize_trace(trace) for trace in raw]
    traces.extend(json.loads(SUPPLEMENT.read_text()))
    by_id = {trace["trace_id"]: trace for trace in traces}
    missing = set(labels) - set(by_id)
    if missing:
        raise ValueError(f"labeled traces absent from source: {sorted(missing)}")
    groups: dict[str, list[dict[str, Any]]] = {}
    for trace in traces:
        session_id = trace.get("meta", {}).get("session_id") or trace["trace_id"]
        groups.setdefault(session_id, []).append(trace)
    for group in groups.values():
        group.sort(key=lambda trace: (trace.get("timestamp") or "", trace["trace_id"]))
    scenarios = _scenario_index()
    records: list[dict[str, Any]] = []
    seen_sessions: set[str] = set()
    for trace_id in sorted(labels):
        selected = by_id[trace_id]
        session_id = selected.get("meta", {}).get("session_id") or trace_id
        if session_id in seen_sessions:
            raise ValueError(f"multiple labeled turns in conversation {session_id}")
        seen_sessions.add(session_id)
        messages: list[dict[str, Any]] = []
        for turn in groups[session_id]:
            messages.extend(message for message in turn.get("trace", [])
                            if message.get("role") in ALLOWED_ROLES)
            if turn["trace_id"] == trace_id:
                break
        else:
            raise ValueError(f"selected turn missing from conversation {trace_id}")
        scenario_id = selected.get("meta", {}).get("scenario_id")
        if scenario_id not in scenarios:
            raise ValueError(f"no source scenario for trace {trace_id}")
        messages.extend(_reference_evidence(scenarios[scenario_id]))
        if not any(message.get("role") == "user" for message in messages):
            raise ValueError(f"missing user request for trace {trace_id}")
        if not any(message.get("role") == "assistant" for message in messages):
            raise ValueError(f"missing assistant reply for trace {trace_id}")
        records.append({"trace_id": trace_id, "trace": messages})
    if Counter(row["label"] for row in labels.values())[0] < 30 or Counter(row["label"] for row in labels.values())[1] < 30:
        raise ValueError("HW5 requires at least 30 Fail and 30 Pass labels")
    EXPORT.write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n")
    return records


def split_data(mode: str = MODE) -> dict[str, list[str]]:
    """Run the HW5 split once, after the fixed inputs exist."""
    if mode != MODE:
        raise ValueError(f"this input set is for {MODE}")
    existing = json.loads(SPLITS.read_text()) if SPLITS.exists() else {}
    if mode in existing:
        raise ValueError(f"{mode} already has a saved split; keep it fixed")
    records = json.loads(EXPORT.read_text())
    return split_labels(mode, fractions=(0.20, 0.40, 0.40), seed=7,
                        min_per_class=10,
                        eligible_trace_ids=[record["trace_id"] for record in records])


def run_development(mode: str, prompt_path: str | Path) -> dict[str, Any]:
    """Register or resume one prompt version and score the development split."""
    from dotenv import load_dotenv

    if mode != MODE:
        raise ValueError(f"this input set is for {MODE}")
    load_dotenv(ROOT / ".env")
    if not os.environ.get("OPENROUTER_API_KEY"):
        raise RuntimeError("OPENROUTER_API_KEY is not configured locally")
    os.environ["CARTWHEEL_JUDGE_TRACE_SOURCE"] = str(EXPORT)
    prompt_file = Path(prompt_path)
    prompt_text = prompt_file.read_text()
    matching = [
        json.loads(path.read_text()) for path in JUDGES.glob(f"{mode}-v*.json")
        if (record := json.loads(path.read_text())).get("prompt_text") == prompt_text
        and record.get("model") == JUDGE_MODEL
    ]
    if len(matching) > 1:
        raise ValueError("multiple judge records match this exact prompt and model")
    judge_id = (matching[0]["judge_id"] if matching else
                register_judge(mode=mode, prompt_text=prompt_text,
                               judge_model=JUDGE_MODEL)["judge_id"])
    run_judge(judge_id, split="dev", batch_size=10)
    development = judge_alignment(judge_id, split="dev")
    REPORTS.mkdir(parents=True, exist_ok=True)
    report = {"judge_id": judge_id, "model": JUDGE_MODEL,
              "prompt_path": str(prompt_file), "split": "dev", **development}
    (REPORTS / f"dev-{judge_id}.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    return report


def run_test(judge_id: str) -> dict[str, Any]:
    """Freeze a registered judge, score its held-out split, and save results.

    A retry resumes cached predictions for the same judge ID. A frozen judge
    is not frozen again, following the handout's interrupted-test procedure.
    """
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    if not os.environ.get("OPENROUTER_API_KEY"):
        raise RuntimeError("OPENROUTER_API_KEY is not configured locally")
    os.environ["CARTWHEEL_JUDGE_TRACE_SOURCE"] = str(EXPORT)
    judge_path = JUDGES / f"{judge_id}.json"
    judge = json.loads(judge_path.read_text())
    if judge["mode"] != MODE or judge["model"] != JUDGE_MODEL:
        raise ValueError("test judge mode/model does not match the fixed HW5 protocol")
    if judge["status"] == "draft":
        freeze_judge(judge_id)
    elif judge["status"] != "frozen":
        raise ValueError(f"unexpected judge status: {judge['status']}")
    run_judge(judge_id, split="test", batch_size=10)
    result = judge_alignment(judge_id, split="test")
    report = {"judge_id": judge_id, "model": JUDGE_MODEL,
              "prompt_path": f"analysis/prompts/{judge_id}.txt", "split": "test", **result}
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"test-{judge_id}.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    return report
