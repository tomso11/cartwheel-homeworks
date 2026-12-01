"""Read-only trace loading and isolated open-coding storage for HW4."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from analysis.helpers.langfuse_io import fetch_traces
from analysis.helpers.selection import load_traces

ROOT = Path(__file__).resolve().parents[2]
LEGACY_STATE = ROOT / 'analysis/state/hw4_open_coding.json'
STATE = ROOT / 'analysis/state/hw4_session_reviews.json'
EXPORT = ROOT / 'traces/support_traces.json'
MANIFEST = ROOT / 'analysis/state/sample_manifest.json'


def read_manifest() -> dict[str, Any]:
    return json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {'batches': []}


def samples() -> dict[str, Any]:
    try:
        traces = fetch_traces(limit=5000)
        if not traces:
            raise ValueError('Langfuse returned no Module 1 scenario traces')
        source, reason = 'Langfuse', None
    except Exception as exc:
        traces = load_traces(EXPORT)
        source, reason = 'Local Module 1 export', str(exc)
    groups: dict[str, list[dict[str, Any]]] = {}
    for t in traces:
        session = t.get('meta', {}).get('session_id') or t['trace_id']
        groups.setdefault(session, []).append(t)
    rows = []
    for session, group in groups.items():
        group.sort(key=lambda t: (t.get('timestamp') or '', t['trace_id']))
        turns = [{'trace_id': t['trace_id'], 'timestamp': t.get('timestamp'),
                  'permalink': t.get('permalink'), 'trace': t.get('trace', []),
                  'has_output': any(m.get('role') == 'assistant' and str(m.get('text') or '').strip()
                                    for m in t.get('trace', []))} for t in group]
        rows.append({'session_id': session, 'meta': group[0].get('meta', {}),
                     'trace_ids': [t['trace_id'] for t in turns], 'turns': turns,
                     'complete': all(t['has_output'] for t in turns)})
    rows.sort(key=lambda x: x['session_id'])
    return {'source': source, 'reason': reason, 'samples': rows}


def requirements() -> list[dict[str, str]]:
    text = (ROOT / 'SPEC.md').read_text()
    matches = list(re.finditer(r'\*\*([A-Z]+-\d+)\.\*\*', text))
    result = []
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[match.end():end]
        body = re.split(r'\n## ', body)[0].strip()
        body = re.sub(r'\n-\s*$', '', body).strip()
        result.append({'id': match.group(1), 'text': body})
    # Tool requirements are identifiers in the specification's tool table.
    contracts = {}
    for line in text.splitlines():
        contract = re.match(r'\| `([^`]+)` \| (.+) \| (.+) \|$', line)
        if contract:
            contracts[contract.group(1)] = f'Success: {contract.group(2)}\nFailure: {contract.group(3)}'
    for line in text.splitlines():
        m = re.match(r'\| (TOOL-\d+) \| `([^`]+)` \| (.+)', line)
        if m:
            body = f'{m.group(2)} | {m.group(3).strip(" |")}'
            if m.group(2) in contracts:
                body += '\n' + contracts[m.group(2)]
            result.append({'id': m.group(1), 'text': body})
    return result


def read_reviews() -> dict[str, Any]:
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def read_legacy_reviews() -> dict[str, Any]:
    return json.loads(LEGACY_STATE.read_text()) if LEGACY_STATE.exists() else {}


def save_review(data: dict[str, Any], sessions: dict[str, dict[str, Any]]) -> None:
    if (not isinstance(data, dict) or data.get('session_id') not in sessions
        or data.get('trace_ids') != sessions[data['session_id']]['trace_ids']
        or data.get('status') not in {'failure', 'no_failure', 'unsure'}
        or type(data.get('unusable')) is not bool
        or not isinstance(data.get('note'), str)
        or not isinstance(data.get('requirements'), list)
        or any(not isinstance(x, str) for x in data['requirements'])
        or not isinstance(data.get('highlights'), list)
        or any(not isinstance(x, dict) or not isinstance(x.get('text'), str)
               or x.get('trace_id') not in data['trace_ids']
               or not isinstance(x.get('note', ''), str)
               or (x.get('message_index') is not None and type(x['message_index']) is not int)
               or (x.get('offset') is not None and type(x['offset']) is not int)
               for x in data['highlights'])):
        raise ValueError('Invalid open-coding review')
    reviews = read_reviews()
    reviews[data['session_id']] = {k: data[k] for k in ('session_id', 'trace_ids', 'status', 'unusable', 'note', 'requirements', 'highlights')}
    STATE.parent.mkdir(parents=True, exist_ok=True)
    temp = STATE.with_suffix('.tmp')
    temp.write_text(json.dumps(reviews, indent=2, ensure_ascii=False) + '\n')
    temp.replace(STATE)
