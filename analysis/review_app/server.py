"""Serve the HW3 pilot review UI without changing the HW4 reference app.

Run from the repository root: uv run python -m analysis.review_app.server
"""

from __future__ import annotations

import json
import re
import sqlite3
import threading
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from agent.auth import AuthContext, can_cancel_order, can_refund_order, can_view_order
from analysis.helpers.langfuse_io import fetch_traces
from analysis.review_app import hw4, hw4_candidates, hw4_labels, hw5, hw7

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SCENARIOS = ROOT / "scenarios"
REVIEWS = SCENARIOS / "pilot_review.jsonl"
HIGHLIGHTS = SCENARIOS / "pilot_highlights.json"
PLANS = SCENARIOS / "support_sample_20.jsonl"
PLAN_REVIEWS = SCENARIOS / "support_sample_20_review.jsonl"
FINAL_SAMPLE = SCENARIOS / "results" / "final_review_sample_15.jsonl"
FINAL_REVIEWS = SCENARIOS / "support_review.jsonl"
WRITE_LOCK = threading.Lock()


def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _atomic_write(path: Path, content: str) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(content)
    temp.replace(path)


def _reply_matches(trace: dict[str, Any], answer: str) -> bool:
    if any(
        msg.get("role") == "assistant" and msg.get("text") == answer
        for msg in trace.get("trace", [])
    ):
        return True
    # A model can return an empty reply. In that case the normalized trace may
    # contain only the root span's structured output, not a plain text message.
    return any(
        msg.get("role") == "assistant"
        and any(part.get("type") == "text" and part.get("content") == answer
                for part in msg.get("parts", []))
        for msg in (trace.get("output") or [])
        if isinstance(msg, dict)
    )


def _source_evidence(scenario: dict[str, Any]) -> dict[str, Any]:
    source = scenario.get("expected", {}).get("source", {})
    kind, ref = source.get("type"), source.get("reference", "")
    evidence: dict[str, Any] = {"type": kind, "reference": ref}
    if kind == "policy_document":
        path = ROOT / "data" / "policies" / f"{ref}.md"
        if path.is_file():
            evidence["text"] = path.read_text().split("---", 2)[-1].strip()
    elif kind == "data_quality_table":
        with sqlite3.connect(f"file:{ROOT / 'data/cartwheel.db'}?mode=ro", uri=True) as db:
            row = db.execute(
                "SELECT entity_type, entity_id, description, expected_handling "
                "FROM data_quality_cases WHERE case_id = ?", (ref,)
            ).fetchone()
        if row:
            evidence["text"] = f"{row[2]} Expected handling: {row[3]}"
            evidence["entity_type"] = row[0]
            evidence["entity_id"] = row[1]
    elif kind == "specification":
        spec = (ROOT / "SPEC.md").read_text()
        clauses = []
        for code in re.findall(r"\b[A-Z]+-\d+\b", ref):
            match = re.search(rf"\*\*{re.escape(code)}\.\*\*\s*([^\n]+)", spec)
            if match:
                clauses.append(f"{code}: {match.group(1).strip()}")
        evidence["text"] = "\n".join(clauses)
    elif kind == "eligibility_function":
        evidence["text"] = "Eligibility is computed by seed/eligibility.py using facts.yaml and the order record. Compare the at-run get_order result before deciding."
    elif kind == "sql":
        evidence["text"] = "The reference points to a database row. Compare the at-run tool result before deciding."

    order_id = scenario.get("tuple", {}).get("order_id")
    if order_id is not None:
        with sqlite3.connect(f"file:{ROOT / 'data/cartwheel.db'}?mode=ro", uri=True) as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT id, user_id, store_id, status, total_cents, ordered_at, shipped_at, "
                "delivered_at, refund_eligible FROM orders WHERE id = ?", (order_id,)
            ).fetchone()
        if row:
            evidence["current_order"] = dict(row)
            evidence["current_order_warning"] = "Current database row; it may differ from the pilot run. Use the trace's tool result for what the agent saw."
    return evidence


def _permission_evidence(
    scenario: dict[str, Any], final: dict[str, Any] | None,
    messages: list[dict[str, Any]],
) -> dict[str, Any]:
    """Explain order-tool authorization without treating current rows as run history."""
    raw_id = final.get("metadata", {}).get("cartwheel.user_id") if final else None
    try:
        user_id = int(raw_id)
    except (TypeError, ValueError):
        return {"summary": "Authenticated user ID is missing from the matched trace."}
    with sqlite3.connect(f"file:{ROOT / 'data/cartwheel.db'}?mode=ro", uri=True) as db:
        user = db.execute("SELECT role, store_id FROM users WHERE id = ?", (user_id,)).fetchone()
        if user is None:
            return {"summary": f"Authenticated user {user_id} is absent from the current database."}
        role, store_id = user
        ctx = AuthContext(user_id=user_id, role=role, store_id=store_id)
        checks = {"get_order": can_view_order, "get_order_product_details": can_view_order,
                  "issue_refund": can_refund_order, "cancel_order": can_cancel_order}
        found = []
        for index, message in enumerate(messages):
            if message.get("role") != "tool_call" or message.get("name") not in checks:
                continue
            args = message.get("arguments") or {}
            order_id = args.get("order_id") if isinstance(args, dict) else None
            if order_id is None:
                continue
            row = db.execute(
                "SELECT user_id, store_id FROM orders WHERE id = ?", (order_id,)
            ).fetchone()
            result = messages[index + 1] if index + 1 < len(messages) and messages[index + 1].get("role") == "tool_result" else None
            value = result.get("content") if result else None
            observed = ("granted" if isinstance(value, dict) and value.get("ok") is True else
                        "denied" if isinstance(value, dict) and value.get("error") == "permission_denied" else
                        "not shown by this tool result")
            evidence = {"tool": message["name"], "order_id": order_id,
                        "caller_id": user_id, "caller_role": role, "caller_store_id": store_id,
                        "observed": observed, "owner_id": row[0] if row else None,
                        "order_store_id": row[1] if row else None}
            if row:
                evidence["expected"] = "granted" if checks[message["name"]](ctx, row[0], row[1]) else "denied"
            if result:
                result["permission_evidence"] = evidence
            found.append(evidence)
    if not found:
        return {"summary": "No order-specific tool call in this trace; an order permission check was not exercised.",
                "caller_id": user_id, "caller_role": role}
    return {"checks": found, "caller_id": user_id, "caller_role": role}


def build_samples() -> list[dict[str, Any]]:
    scenarios = _jsonl(SCENARIOS / "pilot_scenarios.jsonl")
    results = {r["scenario_id"]: r for r in _jsonl(SCENARIOS / "pilot-results.jsonl")}
    with sqlite3.connect(f"file:{ROOT / 'data/cartwheel.db'}?mode=ro", uri=True) as db:
        row = db.execute("SELECT value FROM meta WHERE key = 'world_asof'").fetchone()
    eligibility_as_of = row[0] if row else None
    try:
        traces = fetch_traces(limit=1000)
        trace_error = None
    except Exception as exc:
        traces = []
        trace_error = str(exc)
    by_scenario: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for trace in traces:
        by_scenario[str(trace.get("meta", {}).get("scenario_id"))].append(trace)

    samples = []
    for scenario in scenarios:
        sid = scenario["id"]
        result = results.get(sid, {})
        turns = result.get("turns") or []
        answer = turns[-1].get("agent", "") if turns else ""
        candidates = [
            trace for trace in by_scenario[sid]
            if result.get("model") in trace.get("models", [])
            and _reply_matches(trace, answer)
        ]
        final = max(candidates, key=lambda t: t.get("timestamp") or "", default=None)
        session = final.get("meta", {}).get("session_id") if final else None
        matching = sorted(
            (t for t in by_scenario[sid]
             if session and t.get("meta", {}).get("session_id") == session),
            key=lambda t: t.get("timestamp") or "",
        )
        messages = []
        for index, trace in enumerate(matching, 1):
            if len(matching) > 1:
                messages.append({"role": "observation", "label": f"Turn {index}", "text": ""})
            messages.extend(trace.get("trace", []))
        if not messages:
            for turn in turns:
                messages.extend((
                    {"role": "user", "text": turn.get("user", "")},
                    {"role": "assistant", "text": turn.get("agent", "")},
                ))
        messages = [dict(message) for message in messages]
        permission = _permission_evidence(scenario, final, messages)
        samples.append({
            "trace_id": final.get("trace_id") if final else f"missing:{sid}",
            "trace_ids": [t["trace_id"] for t in matching],
            "run_started_at": matching[0].get("timestamp") if matching else None,
            "run_finished_at": matching[-1].get("timestamp") if matching else None,
            "eligibility_as_of": eligibility_as_of,
            "permalink": final.get("permalink") if final else None,
            "trace": messages,
            "meta": {"role": scenario.get("tuple", {}).get("role"),
                     "scenario_id": sid, "session_id": session,
                     "planned_user_id": scenario.get("tuple", {}).get("user_id"),
                     "authenticated_user_id": final.get("metadata", {}).get("cartwheel.user_id") if final else None,
                     "model": result.get("model")},
            "flags": (["Trace unavailable: " + trace_error] if trace_error else
                      ["Matching trace not found"] if not final else []),
            "scenario": scenario,
            "result": result,
            "source_evidence": _source_evidence(scenario),
            "permission": permission,
        })
    return samples


class Handler(BaseHTTPRequestHandler):
    samples: list[dict[str, Any]] = []
    hw4_data: dict[str, Any] | None = None

    def log_message(self, _format: str, *_args: Any) -> None:
        pass

    def _send(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path in {"/hw4", "/hw4/labels", "/hw4/candidates", "/hw5/review", "/hw7"}:
            page = {"/hw4": "hw4.html", "/hw4/labels": "hw4_labels.html",
                    "/hw4/candidates": "hw4_candidates.html", "/hw5/review": "hw5_review.html",
                    "/hw7": "hw7.html"}[path]
            body = (HERE / page).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/hw4/samples":
            if type(self).hw4_data is None:
                type(self).hw4_data = hw4.samples()
            self._send(type(self).hw4_data)
        elif path == "/api/hw5/candidate":
            from urllib.parse import parse_qs, urlsplit

            trace_id = parse_qs(urlsplit(self.path).query).get("trace", [""])[0]
            try:
                self._send(hw5.candidate(trace_id))
            except ValueError as exc:
                self._send({"error": str(exc)}, 404)
        elif path == "/api/hw7/runs":
            self._send(hw7.snapshot())
        elif path == "/api/hw7/case":
            from urllib.parse import parse_qs, urlsplit

            query = parse_qs(urlsplit(self.path).query)
            period = query.get("period", [""])[0]
            trace_id = query.get("trace", [""])[0]
            try:
                self._send(hw7.case(period, trace_id))
            except ValueError as exc:
                self._send({"error": str(exc)}, 404)
        elif path == "/api/hw4/candidate-sessions":
            if type(self).hw4_data is None:
                type(self).hw4_data = hw4.samples()
            wanted = {case['session_id'] for case in hw4_candidates.snapshot()['cases']}
            self._send({'samples': [sample for sample in type(self).hw4_data['samples']
                                    if sample['session_id'] in wanted]})
        elif path == "/api/hw4/labels":
            self._send(hw4_labels.snapshot())
        elif path == "/api/hw4/candidates":
            self._send(hw4_candidates.snapshot())
        elif path == "/api/hw4/manifest":
            self._send(hw4.read_manifest())
        elif path == "/api/hw4/requirements":
            self._send(hw4.requirements())
        elif path == "/api/hw4/reviews":
            self._send(hw4.read_reviews())
        elif path == "/api/hw4/legacy-reviews":
            self._send(hw4.read_legacy_reviews())
        elif path in {"/", "/pilot", "/final"}:
            body = (HERE / ("index.html" if path == "/pilot" else "plans.html")).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/plans":
            self._send(_jsonl(PLANS))
        elif path == "/api/plan-reviews":
            self._send(_jsonl(PLAN_REVIEWS))
        elif path == "/api/final-plans":
            self._send(_jsonl(FINAL_SAMPLE))
        elif path == "/api/final-reviews":
            self._send(_jsonl(FINAL_REVIEWS))
        elif path == "/api/samples":
            self._send(self.samples)
        elif path == "/api/reviews":
            self._send(_jsonl(REVIEWS))
        elif path == "/api/annotations":
            self._send(json.loads(HIGHLIGHTS.read_text()) if HIGHLIGHTS.exists() else [])
        elif path in {"/api/suggestions", "/api/patterns", "/api/graph"}:
            self._send({"nodes": [], "clusters": []} if path == "/api/graph" else
                       {} if path == "/api/patterns" else [])
        else:
            self._send({"error": "not found"}, 404)

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path not in {"/api/hw7/review", "/api/hw7/sync", "/api/hw5/label", "/api/hw4/candidates", "/api/hw4/labels", "/api/hw4/labels/batch", "/api/hw4/labels/bulk-absent", "/api/hw4/suggestion-review", "/api/hw4/reviews", "/api/reviews", "/api/annotations", "/api/refresh",
                        "/api/plan-reviews", "/api/final-reviews"}:
            self._send({"error": "not found"}, 404)
            return
        if path == "/api/refresh":
            type(self).samples = build_samples()
            self._send({"ok": True, "count": len(type(self).samples)})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 1_000_000:
                raise ValueError("invalid body length")
            data = json.loads(self.rfile.read(length))
        except (ValueError, json.JSONDecodeError):
            self._send({"error": "invalid JSON body"}, 400)
            return
        with WRITE_LOCK:
            if path == "/api/hw7/review":
                try:
                    record = hw7.save_review(data)
                except ValueError as exc:
                    self._send({"error": str(exc)}, 400)
                    return
                self._send({"ok": True, "review": record})
                return
            elif path == "/api/hw7/sync":
                try:
                    self._send({"ok": True, **hw7.sync_artifacts()})
                except Exception as exc:
                    self._send({"error": "GitHub artifact import failed: " + str(exc)}, 503)
                return
            elif path == "/api/hw5/label":
                try:
                    record = hw5.save_label(data)
                except ValueError as exc:
                    self._send({"error": str(exc)}, 400)
                    return
                self._send({"ok": True, "label": record})
                return
            elif path == "/api/hw4/candidates":
                try:
                    hw4_candidates.save_decision(data)
                except ValueError as exc:
                    self._send({"error": str(exc)}, 400)
                    return
            elif path in {"/api/hw4/labels", "/api/hw4/labels/batch", "/api/hw4/labels/bulk-absent", "/api/hw4/suggestion-review"}:
                try:
                    if path in {"/api/hw4/labels", "/api/hw4/labels/batch", "/api/hw4/labels/bulk-absent"}:
                        if type(self).hw4_data is None:
                            type(self).hw4_data = hw4.samples()
                        sessions = {s["session_id"]: s for s in type(self).hw4_data["samples"]}
                        if path == "/api/hw4/labels":
                            hw4_labels.save_label(data, sessions)
                        elif path == "/api/hw4/labels/batch":
                            result = hw4_labels.save_judgments(data, sessions)
                            self._send({"ok": True, **result})
                            return
                        else:
                            result = hw4_labels.save_remaining_absent(data, sessions)
                            self._send({"ok": True, **result})
                            return
                    else:
                        hw4_labels.review_suggestion(data)
                except ValueError as exc:
                    self._send({"error": str(exc)}, 400)
                    return
                except Exception as exc:
                    self._send({"error": "Langfuse score write failed; judgment was not saved locally: " + str(exc)}, 503)
                    return
            elif path == "/api/hw4/reviews":
                try:
                    if type(self).hw4_data is None:
                        type(self).hw4_data = hw4.samples()
                    hw4.save_review(data, {s["session_id"]: s for s in type(self).hw4_data["samples"]})
                except ValueError as exc:
                    self._send({"error": str(exc)}, 400)
                    return
            elif path in {"/api/plan-reviews", "/api/final-reviews"}:
                plan_file = FINAL_SAMPLE if path == "/api/final-reviews" else PLANS
                review_file = FINAL_REVIEWS if path == "/api/final-reviews" else PLAN_REVIEWS
                plans = _jsonl(plan_file)
                valid_ids = {p["id"] for p in plans}
                if (not isinstance(data, dict)
                    or data.get("scenario_id") not in valid_ids
                    or data.get("decision") not in {"accept", "revise", "reject"}
                    or not isinstance(data.get("reason"), str)
                    or not data["reason"].strip()
                    or not (data.get("change") is None or isinstance(data.get("change"), str))
                    or (data["decision"] == "revise" and not data.get("change"))):
                    self._send({"error": "plan review needs a valid ID, decision, reason, and a change for revisions"}, 400)
                    return
                existing = _jsonl(review_file)
                reviews = {r["scenario_id"]: r for r in existing}
                reviews[data["scenario_id"]] = {
                    "scenario_id": data["scenario_id"],
                    "decision": data["decision"],
                    "reason": data["reason"].strip(),
                    "change": data["change"].strip() if data.get("change") else None,
                }
                ordered = [reviews[p["id"]] for p in plans if p["id"] in reviews]
                ordered.extend(r for r in existing if r["scenario_id"] not in valid_ids)
                _atomic_write(review_file, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in ordered))
            elif path == "/api/annotations":
                if not isinstance(data, list):
                    self._send({"error": "expected a list"}, 400)
                    return
                _atomic_write(HIGHLIGHTS, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
            else:
                valid_ids = {s["scenario"]["id"] for s in self.samples}
                if (not isinstance(data, dict)
                    or data.get("scenario_id") not in valid_ids
                    or type(data.get("scenario_valid")) is not bool
                    or type(data.get("confirmed_failure")) is not bool
                    or (data["confirmed_failure"] and not data["scenario_valid"])
                    or not isinstance(data.get("evidence"), str)
                    or not data["evidence"].strip()
                    or not (data.get("scenario_change") is None or
                            isinstance(data.get("scenario_change"), str))):
                    self._send({"error": "review needs a valid scenario ID, two decisions, evidence, and a change or null"}, 400)
                    return
                reviews = {r["scenario_id"]: r for r in _jsonl(REVIEWS)}
                reviews[data["scenario_id"]] = {
                    key: data[key] for key in ("scenario_id", "scenario_valid",
                                          "confirmed_failure", "evidence", "scenario_change")
                }
                ordered = [reviews[s["scenario"]["id"]] for s in self.samples
                           if s["scenario"]["id"] in reviews]
                _atomic_write(REVIEWS, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in ordered))
        self._send({"ok": True})


def main() -> None:
    load_dotenv(ROOT / ".env")
    Handler.samples = build_samples()
    print(f"Plan review: http://127.0.0.1:8022 ({len(_jsonl(PLANS))} candidates)", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8022), Handler).serve_forever()


if __name__ == "__main__":
    main()
