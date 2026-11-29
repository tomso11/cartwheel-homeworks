"""Check OpenRouter credit headroom and measure usage around a model run.

This script makes only read-only OpenRouter API calls. Snapshots contain billing
totals but no API key and live outside the repository by default.

    uv run python scripts/openrouter_usage.py status
    uv run python scripts/openrouter_usage.py start hw7-baseline
    # Run the agent or judge.
    uv run python scripts/openrouter_usage.py finish hw7-baseline

The usage difference includes any other calls made with the same key between
the snapshots. Take snapshots immediately around one run for a useful estimate.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

API_ROOT = "https://openrouter.ai/api/v1"
REPO_ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_ROOT = Path.home() / ".codex" / "openrouter-usage"


def _api_key() -> str:
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if key:
        return key
    env_file = REPO_ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            name, separator, value = line.partition("=")
            if separator and name.strip() == "OPENROUTER_API_KEY":
                key = value.strip().strip('"\'')
                if key:
                    return key
    raise RuntimeError("OPENROUTER_API_KEY is missing from the environment and .env")


def _get_data(endpoint: str, key: str) -> dict[str, Any]:
    request = urllib.request.Request(
        f"{API_ROOT}/{endpoint}",
        headers={"Authorization": f"Bearer {key}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"OpenRouter {endpoint} request failed (HTTP {exc.code})") from None
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), dict):
        raise RuntimeError(f"OpenRouter {endpoint} response lacks data")
    return payload["data"]


def _amount(data: dict[str, Any], name: str) -> float | None:
    value = data.get(name)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RuntimeError(f"OpenRouter returned an invalid {name}")
    return float(value)


def fetch_snapshot() -> dict[str, Any]:
    key = _api_key()
    credits = _get_data("credits", key)
    current_key = _get_data("key", key)
    purchased = _amount(credits, "total_credits")
    used = _amount(credits, "total_usage")
    return {
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
        "account_total_credits_usd": purchased,
        "account_total_usage_usd": used,
        "account_remaining_usd": purchased - used if purchased is not None and used is not None else None,
        "key_usage_usd": _amount(current_key, "usage"),
        "key_limit_remaining_usd": _amount(current_key, "limit_remaining"),
    }


def _run_dir(run_name: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", run_name):
        raise ValueError("run name must contain only letters, numbers, - and _")
    return SNAPSHOT_ROOT / run_name


def _write_snapshot(path: Path, snapshot: dict[str, Any]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        json.dump(snapshot, output, indent=2, sort_keys=True)
        output.write("\n")


def usage_delta(before: dict[str, Any], after: dict[str, Any]) -> dict[str, float]:
    result: dict[str, float] = {}
    for name in ("account_total_usage_usd", "key_usage_usd"):
        first, last = before.get(name), after.get(name)
        if not isinstance(first, (int, float)) or not isinstance(last, (int, float)):
            raise ValueError(f"cannot compare missing {name}")
        difference = float(last) - float(first)
        if difference < 0:
            raise ValueError(f"{name} decreased; check whether the key or billing account changed")
        result[name] = difference
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("status", "start", "finish"))
    parser.add_argument("run_name", nargs="?", help="required for start and finish")
    args = parser.parse_args()

    if args.action == "status":
        if args.run_name:
            parser.error("status does not take a run name")
        snapshot = fetch_snapshot()
        print(f"Account credits remaining: ${snapshot['account_remaining_usd']:.4f}")
        remaining = snapshot["key_limit_remaining_usd"]
        print(f"Current key limit remaining: ${remaining:.4f}" if remaining is not None else "Current key has no spending limit")
        return

    if not args.run_name:
        parser.error(f"{args.action} requires a run name")
    directory = _run_dir(args.run_name)
    before_path, after_path = directory / "before.json", directory / "after.json"
    if args.action == "start":
        if before_path.exists():
            raise RuntimeError(f"snapshot already exists: {before_path}")
        _write_snapshot(before_path, fetch_snapshot())
        print(f"Saved before snapshot: {before_path}")
        return

    if not before_path.exists():
        raise RuntimeError(f"before snapshot is missing: {before_path}")
    if after_path.exists():
        raise RuntimeError(f"after snapshot already exists: {after_path}")
    before = json.loads(before_path.read_text(encoding="utf-8"))
    after = fetch_snapshot()
    delta = usage_delta(before, after)
    _write_snapshot(after_path, after)
    print(f"Saved after snapshot: {after_path}")
    print(f"Current key usage increase: ${delta['key_usage_usd']:.4f}")
    print(f"Account usage increase: ${delta['account_total_usage_usd']:.4f}")


if __name__ == "__main__":
    main()
