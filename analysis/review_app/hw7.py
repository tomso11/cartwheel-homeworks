"""Review HW7 random samples and risk flags without changing judge scores."""

from __future__ import annotations

import base64
import io
import json
import re
import subprocess
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from monitoring import run as monitor

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "monitoring" / "results"
REVIEWS = ROOT / "analysis" / "state" / "hw7_monitor_reviews.jsonl"
REPO = "tomso11/cartwheel-homeworks"


def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _results() -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for path in sorted(RESULTS.glob("*.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        label = row.get("period")
        if isinstance(label, str) and isinstance(row.get("random_verdicts"), dict) and isinstance(row.get("risk_verdicts"), dict):
            found[label] = row
    return found


def _reviews() -> dict[str, dict[str, Any]]:
    return {row["trace_id"]: row for row in _jsonl(REVIEWS)}


def snapshot() -> dict[str, Any]:
    """List random conversations and extra risk flags; repeated traces share a review."""
    saved = _reviews()
    runs = []
    for label, result in _results().items():
        random = result["random_verdicts"]
        risk = result["risk_verdicts"]
        flagged = {trace_id for trace_id, value in random.items() if value == 1} | {
            trace_id for trace_id, value in risk.items() if value == 1
        }
        review_ids = sorted(set(random) | flagged, key=lambda trace_id: (trace_id not in flagged, trace_id))
        runs.append({
            "period": label,
            "conversation_count": result.get("conversation_count"),
            "random_count": result.get("random_count"),
            "risk_count": result.get("risk_count"),
            "raw_rate": result.get("raw_rate"),
            "corrected_rate": result.get("corrected_rate"),
            "ci_low": result.get("ci_low"),
            "ci_high": result.get("ci_high"),
            "flagged_count": len(flagged),
            "cases": [{"trace_id": trace_id, "random": trace_id in random,
                       "risk": trace_id in risk, "judge_flag": int(trace_id in flagged),
                       "review": saved.get(trace_id)} for trace_id in review_ids],
        })
    return {"runs": runs, "review_count": len(saved)}


def _traces_for(result: dict[str, Any]) -> list[dict[str, Any]]:
    monitor.load_env()
    label = result["period"]
    config = monitor._config()
    if label in {"before", "after"}:
        period = next(row for row in config["periods"] if row["label"] == label)
        return monitor._period_traces(period, set(monitor._scenario_map()))
    match = re.fullmatch(r"last-(\d+(?:\.\d+)?)h-(\d{8}T\d{6}Z)", label)
    if not match:
        raise ValueError("unknown HW7 result period")
    end = datetime.strptime(match.group(2), "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    start = end - timedelta(hours=float(match.group(1)))
    return [trace for trace in monitor._langfuse_window(start, end)
            if trace["meta"].get("session_id") and trace.get("models") == [config["model"]]]


@lru_cache(maxsize=12)
def _period_data(period: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    result = _results()[period]
    traces = _traces_for(result)
    scenarios = monitor._scenario_map() if period in {"before", "after"} else None
    return traces, monitor.build_conversations(traces, result["model"], scenarios)


def case(period: str, trace_id: str) -> dict[str, Any]:
    results = _results()
    if period not in results:
        raise ValueError("unknown HW7 result period")
    result = results[period]
    random = result["random_verdicts"]
    risk = result["risk_verdicts"]
    if trace_id not in random and risk.get(trace_id) != 1:
        raise ValueError("trace is not in the random sample or flagged risk group")
    traces, conversations = _period_data(period)
    selected = next((row for row in conversations if row["id"] == trace_id), None)
    if selected is None:
        raise ValueError("selected conversation could not be found in its source traces")
    turns = sorted((trace for trace in traces if trace["meta"].get("session_id") == selected["session_id"]),
                   key=lambda trace: (trace.get("timestamp") or "", trace["id"]))
    scenario_id = selected["scenario_id"] or (turns[0]["meta"].get("scenario_id") if turns else None)
    scenario = monitor._scenario_map().get(scenario_id) if scenario_id else None
    return {
        "period": period, "trace_id": trace_id, "scenario_id": scenario_id,
        "session_id": selected["session_id"], "random": trace_id in random,
        "risk": trace_id in risk, "judge_flag": int(random.get(trace_id) == 1 or risk.get(trace_id) == 1),
        "review": _reviews().get(trace_id),
        "scenario_expected": scenario.get("expected") if scenario else None,
        "turns": [{"trace_id": trace["id"], "timestamp": trace.get("timestamp"),
                   "messages": trace["trace"]} for trace in turns],
    }


def save_review(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("expected a review object")
    period, trace_id = data.get("period"), data.get("trace_id")
    status, note = data.get("status"), data.get("note")
    result = _results().get(period)
    if result is None or not isinstance(trace_id, str) or not re.fullmatch(r"[0-9a-f]{32}", trace_id):
        raise ValueError("unknown HW7 period or trace")
    random = result["random_verdicts"]
    risk = result["risk_verdicts"]
    if trace_id not in random and risk.get(trace_id) != 1:
        raise ValueError("only random-sample traces and flagged risk traces can be reviewed here")
    judge_flag = random.get(trace_id) == 1 or risk.get(trace_id) == 1
    allowed = {"confirmed_failure", "false_alarm", "unsure"} if judge_flag else {
        "missed_failure", "correct_pass", "unsure"
    }
    if status not in allowed or not isinstance(note, str):
        raise ValueError("choose a decision and provide a note")
    if status != "unsure" and not note.strip():
        raise ValueError("write a short evidence note for your decision")
    row = {"trace_id": trace_id, "period": period, "status": status,
           "note": note.strip(), "reviewed_at": datetime.now(timezone.utc).isoformat()}
    REVIEWS.parent.mkdir(parents=True, exist_ok=True)
    with REVIEWS.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args: Any, **_kwargs: Any) -> None:
        return None


def _github_headers() -> dict[str, str]:
    credentials = subprocess.run(
        ["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n",
        text=True, capture_output=True, check=True,
    ).stdout
    fields = dict(line.split("=", 1) for line in credentials.splitlines() if "=" in line)
    auth = base64.b64encode((fields["username"] + ":" + fields["password"]).encode()).decode()
    return {"Authorization": "Basic " + auth, "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "cartwheel-hw7-review"}


def sync_artifacts(max_runs: int = 20) -> dict[str, Any]:
    """Import recent successful GitHub monitor artifacts; makes no model calls."""
    headers = _github_headers()
    base = f"https://api.github.com/repos/{REPO}"

    def get_json(url: str) -> dict[str, Any]:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
            return json.load(response)

    runs = get_json(base + "/actions/workflows/monitor.yml/runs?per_page=" + str(max_runs))["workflow_runs"]
    imported: list[str] = []
    RESULTS.mkdir(parents=True, exist_ok=True)
    for run in runs:
        if run.get("conclusion") != "success":
            continue
        artifacts = get_json(base + f"/actions/runs/{run['id']}/artifacts")["artifacts"]
        for artifact in artifacts:
            if artifact.get("expired") or not artifact.get("name", "").startswith("cartwheel-monitor-"):
                continue
            request = urllib.request.Request(artifact["archive_download_url"], headers=headers)
            try:
                urllib.request.build_opener(_NoRedirect).open(request, timeout=30)
            except urllib.error.HTTPError as exc:
                if exc.code != 302:
                    raise
                download_url = exc.headers["Location"]
            else:
                raise ValueError("GitHub artifact did not return a download URL")
            with urllib.request.urlopen(urllib.request.Request(download_url, headers={"User-Agent": "cartwheel-hw7-review"}), timeout=30) as response:
                archive = zipfile.ZipFile(io.BytesIO(response.read()))
            for name in archive.namelist():
                if not re.fullmatch(r"results/[A-Za-z0-9_-]+\.json", name):
                    continue
                content = archive.read(name)
                result = json.loads(content)
                if not isinstance(result.get("period"), str) or not isinstance(result.get("random_verdicts"), dict):
                    continue
                target = RESULTS / Path(name).name
                if not target.exists():
                    target.write_bytes(content)
                    imported.append(result["period"])
    return {"imported": imported, "run_count": len(runs)}
