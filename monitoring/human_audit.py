"""Summarize human review of the HW7 after-period random sample.

This is a separate audit of the frozen judge. It does not rewrite Langfuse
scores, the judge calibration, or the two-period monitoring history.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AFTER = ROOT / "monitoring" / "results" / "after.json"
REVIEWS = ROOT / "analysis" / "state" / "hw7_monitor_reviews.jsonl"
OUTPUT = ROOT / "monitoring" / "human_audit.json"

HUMAN_FAILURE = {
    "confirmed_failure": 1,
    "missed_failure": 1,
    "false_alarm": 0,
    "correct_pass": 0,
}


def build_audit() -> dict:
    result = json.loads(AFTER.read_text(encoding="utf-8"))
    reviews = {
        row["trace_id"]: row
        for line in REVIEWS.read_text(encoding="utf-8").splitlines()
        if line.strip()
        for row in [json.loads(line)]
    }
    cases = []
    for trace_id, verdict in result["random_verdicts"].items():
        review = reviews.get(trace_id)
        if review is None or review.get("status") not in HUMAN_FAILURE:
            raise ValueError(f"random conversation {trace_id} needs a definite human review")
        human = HUMAN_FAILURE[review["status"]]
        if (verdict == 1 and review["status"] not in {"confirmed_failure", "false_alarm"}) or (
            verdict == 0 and review["status"] not in {"missed_failure", "correct_pass"}
        ):
            raise ValueError(f"review status conflicts with the saved judge verdict for {trace_id}")
        cases.append({
            "trace_id": trace_id,
            "judge_flag": verdict,
            "human_failure": human,
            "review_status": review["status"],
            "reviewed_at": review["reviewed_at"],
        })
    n = len(cases)
    if n != result["random_count"] or n != 10:
        raise ValueError("the after-period random audit must contain all 10 conversations")
    counts = {
        "true_positive": sum(c["judge_flag"] == 1 and c["human_failure"] == 1 for c in cases),
        "false_positive": sum(c["judge_flag"] == 1 and c["human_failure"] == 0 for c in cases),
        "false_negative": sum(c["judge_flag"] == 0 and c["human_failure"] == 1 for c in cases),
        "true_negative": sum(c["judge_flag"] == 0 and c["human_failure"] == 0 for c in cases),
    }
    return {
        "period": "after",
        "judge_id": result["judge_id"],
        "model": result["model"],
        "random_sample_count": n,
        "judge_flag_count": sum(c["judge_flag"] for c in cases),
        "judge_raw_flag_rate": result["raw_rate"],
        "judge_corrected_estimate": result["corrected_rate"],
        "judge_corrected_interval": [result["ci_low"], result["ci_high"]],
        "human_failure_count": sum(c["human_failure"] for c in cases),
        "human_sample_rate": round(sum(c["human_failure"] for c in cases) / n, 4),
        "judge_vs_human": counts,
        "reviewed_through": max(c["reviewed_at"] for c in cases),
        "scope": "All 10 randomly selected after-period conversations; not all 50 conversations.",
        "cases": cases,
    }


def main() -> None:
    audit = build_audit()
    OUTPUT.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"after random sample: {audit['human_failure_count']}/{audit['random_sample_count']} "
        f"human-confirmed failures; {audit['judge_vs_human']}"
    )


if __name__ == "__main__":
    main()
