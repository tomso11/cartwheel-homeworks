"""Run the HW9 proxy judge on the frozen HW5 conversation inputs.

Only the selected split is sent to the model. Completed responses are saved
after each call so an interrupted development run can resume without paying
for the same example twice.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import litellm

from observability.instrument import load_env


ROOT = Path(__file__).resolve().parents[1]
JUDGE_PATH = ROOT / "analysis/state/judges/missed_available_record-v0.json"
INPUT_PATH = ROOT / "analysis/state/hw5_trace_inputs.json"
SPLIT_PATH = ROOT / "analysis/state/splits.json"
RESULTS = ROOT / "cascade/results"

CONFIDENCE_INSTRUCTION = """

For this proxy run, return a JSON object with exactly these fields, in order:
{"critique": "Specific evidence for the decision", "result": "Pass or Fail", "confidence": 0.0}
Confidence is a number from 0 to 1 expressing how likely your Pass/Fail verdict
is correct. Use the same Pass/Fail criterion and evidence rules above.
"""


def read_json(path: Path) -> dict | list:
    return json.loads(path.read_text())


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def parse_response(text: str) -> tuple[str, float, str]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("proxy response did not contain a JSON object")
        data = json.loads(text[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("proxy response must be a JSON object")
    result = data.get("result")
    confidence = data.get("confidence")
    critique = data.get("critique")
    if result not in ("Pass", "Fail"):
        raise ValueError("proxy result must be Pass or Fail")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
        raise ValueError("proxy confidence must be a number from 0 to 1")
    if not isinstance(critique, str) or not critique.strip():
        raise ValueError("proxy critique must be nonempty")
    return result, float(confidence), critique


def run(model: str, split: str, output: Path) -> dict:
    if split == "test":
        selection_path = RESULTS / "selection.json"
        if not selection_path.exists():
            raise ValueError("freeze a development threshold before running test")
        selection = read_json(selection_path)
        if not selection.get("threshold_frozen") or selection["proxy_model"] != model:
            raise ValueError("test model does not match the frozen selection")
        if (RESULTS / "check.json").exists():
            raise ValueError("the one-time test check already exists")
    elif split != "dev":
        raise ValueError("split must be dev or test")
    load_env()
    judge = read_json(JUDGE_PATH)
    prompt = judge["prompt_text"] + CONFIDENCE_INSTRUCTION
    prompt_hash = hashlib.sha256(prompt.encode()).hexdigest()
    if split == "test" and (selection["proxy_prompt_hash"] != prompt_hash
                            or selection["oracle_prompt_hash"] != judge["prompt_hash"]):
        raise ValueError("frozen prompt hashes differ from the test prompts")
    ids = read_json(SPLIT_PATH)["missed_available_record"][split]
    traces = {item["trace_id"]: item["trace"] for item in read_json(INPUT_PATH)}
    if len(ids) != len(set(ids)) or set(ids) - set(traces):
        raise ValueError("development split has duplicate or missing inputs")

    if output.exists():
        saved = read_json(output)
        if saved["model"] != model or saved["split"] != split or saved["prompt_hash"] != prompt_hash:
            raise ValueError("saved proxy result uses a different model, split, or prompt")
    else:
        saved = {"model": model, "split": split, "prompt_hash": prompt_hash, "records": {}}

    for index, trace_id in enumerate(ids, 1):
        if trace_id in saved["records"]:
            continue
        for attempt in range(1, 4):
            response = litellm.completion(
                model=model,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": "--- Trace to evaluate ---\n" + json.dumps(traces[trace_id], ensure_ascii=False)},
                ],
                temperature=0,
                max_tokens=400,
                response_format={"type": "json_object"},
            )
            try:
                result, confidence, critique = parse_response(response.choices[0].message.content or "")
                break
            except ValueError:
                if attempt == 3:
                    raise
                print(f"{index}/{len(ids)} malformed response; retrying unchanged request", flush=True)
        usage = response.usage
        saved["records"][trace_id] = {
            "result": result,
            "confidence": confidence,
            "critique": critique,
            "input_tokens": int(usage.prompt_tokens),
            "output_tokens": int(usage.completion_tokens),
        }
        write_json(output, saved)
        print(f"{index}/{len(ids)} saved", flush=True)
    return saved


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the HW9 development proxy judge")
    parser.add_argument("--model", required=True)
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or RESULTS / f"proxy-{args.split}-{args.model.replace('/', '_')}.json"
    result = run(args.model, args.split, output)
    print(f"Saved {len(result['records'])} proxy verdicts to {output}")


if __name__ == "__main__":
    main()
