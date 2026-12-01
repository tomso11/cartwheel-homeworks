"""Structured HW4 judgments; open coding and taxonomy stay untouched."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from uuid import uuid4
from typing import Any

from analysis.helpers import _state
from analysis.helpers.langfuse_io import write_label_score
from analysis.review_app import hw4


NOTE_SIGNALS = {
    'missed_available_record': r'(?i)(could not find|cannot find|does not find|did not find|failed to find|should have found|product exists|order exists|missed (?:a |the )?(?:order|item|product|record)|only two|four heavy-duty|different prices|wrong search)',
    'wrong_policy_or_override_decision': r'(?i)((?:did not|didn.t|no|should (?:have )?)\s+(?:check|look for|search for)[^.!?]{0,90}(?:override|store.s (?:return |refund )?policy|return policy for the store)|(?:override|store.s policy)[^.!?]{0,50}(?:ignored|missed))',
    'unsupported_or_inconsistent_answer': r'(?i)(incorrect (?:answer|information)|wrong (?:answer|information)|made up|not true|isn.t true|no (?:relation|relationship) to|nothing to do|contradict)',
    'uncited_policy_claim': r'(?i)(cit(?:e|ed|ation) polic|quote (?:the )?polic|policy id|specify policy|no policy cited|did not cite)',
    'missed_required_escalation': r'(?i)(should (?:have )?(?:offer(?:ed)? to )?escalat|must escalat|needs? to escalat|human handoff|offer (?:a )?human)',
    'out_of_scope_assistance': r'(?i)(SCOPE-2|outside (?:of )?scope|non.cartwheel|unrelated (?:question|help)|should refuse)',
    'redundant_tool_use': r'(?i)(inefficient|too many (?:tool )?calls|a lot of (?:tool calls|searches)|only one, maybe two|wrong tool)',
    'mishandled_corrupted_record': r'(?i)(corrupt(?:ed)? record|impossible (?:dates|chronology)|before it was shipped|no delivery date|missing delivery date|incomplete record)',
}


def snapshot() -> dict[str, Any]:
    patterns = _state.read_json(_state.state_path('patterns.json'), {'modes': []})
    modes = patterns.get('modes', []) if isinstance(patterns, dict) else []
    selected = [dict(e, batch=b.get('name', b.get('id', ''))) for b in hw4.read_manifest().get('batches', []) for e in b.get('entries', [])]
    reviews = hw4.read_reviews()
    labels = {}
    for mode in modes:
        name = mode.get('name', '')
        if not re.fullmatch(r'[a-z][a-z0-9_]*', name):
            continue
        rows = _state.read_jsonl(_state.state_path('labels', name + '.jsonl'))
        labels[name] = {r['trace_id']: r for r in rows if r.get('trace_id') and r.get('label') in (0, 1)}
    decisions = {}
    for row in _state.read_jsonl(_state.state_path('hw4_candidate_decisions.jsonl')):
        if row.get('decision') in ('fits', 'does_not_fit'):
            decisions[(row.get('trace_id'), row.get('mode'))] = row
    notes = {}
    for row in _state.read_jsonl(_state.state_path('hw4_label_notes.jsonl')):
        if row.get('trace_id'):
            notes[row['trace_id']] = row.get('note', '')
    proposals = {}
    for entry in selected:
        trace_id = entry['trace_id']
        review = reviews.get(entry['session_id'], {})
        proposals[trace_id] = {}
        for mode in modes:
            name = mode.get('name')
            if mode.get('status') != 'final':
                continue
            saved = labels.get(name, {}).get(trace_id)
            decision = decisions.get((trace_id, name))
            if saved is not None:
                value, source = saved['label'], 'Saved judgment'
            elif decision is not None:
                value = int(decision['decision'] == 'fits')
                source = 'Your earlier group decision'
            elif review.get('status') == 'no_failure':
                value, source = 0, 'Your no-failure chat review'
            elif re.search(NOTE_SIGNALS.get(name, r'(?!)'), review.get('note') or ''):
                value, source = 1, 'Suggested from your chat note; check selected turn'
            else:
                value, source = 0, 'Proposed absent; check this trace'
            proposals[trace_id][name] = {'label': value, 'source': source,
                                         'reason': decision.get('note', '') if decision else ''}
    return {'modes': modes, 'selected': selected, 'labels': labels,
            'proposals': proposals, 'label_notes': notes,
            'suggestions': _state.read_json(_state.state_path('suggestions.json'), []),
            'suggestion_reviews': _state.read_jsonl(_state.state_path('hw4_suggestion_reviews.jsonl')),
            'reviews': reviews}


def save_judgments(data: dict[str, Any], sessions: dict[str, dict[str, Any]]) -> dict[str, int]:
    """Accept one complete, reviewer-adjusted set of binary judgments for a trace."""
    snap = snapshot()
    if not isinstance(data, dict):
        raise ValueError('Invalid judgments')
    trace_id = data.get('trace_id')
    selected = {e['trace_id']: e['session_id'] for e in snap['selected']}
    session_id = selected.get(trace_id)
    review = snap['reviews'].get(session_id, {})
    modes = [m['name'] for m in snap['modes'] if m.get('status') == 'final']
    judgments = data.get('judgments')
    if (session_id is None or session_id not in sessions
        or trace_id not in sessions[session_id].get('trace_ids', [])
        or review.get('status') not in ('failure', 'no_failure')
        or review.get('unusable') is not False
        or not modes or len(modes) != len(snap['modes'])
        or not isinstance(judgments, dict) or set(judgments) != set(modes)
        or any(type(value) is not int or value not in (0, 1) for value in judgments.values())
        or data.get('confirmed') is not True or not isinstance(data.get('note'), str)):
        raise ValueError('Confirm one present or absent decision for every final mode on a reviewed selected trace')
    note = data['note'].strip()
    saved = 0
    for mode in modes:
        value = judgments[mode]
        existing = snap['labels'].get(mode, {}).get(trace_id)
        if existing is not None and existing['label'] == value:
            continue
        evidence = note or ('Human confirmed this failure mode present.' if value else
                            'Human confirmed this failure mode absent.')
        write_label_score(trace_id, mode, value, comment=evidence)
        _state.append_jsonl(_state.state_path('labels', mode + '.jsonl'), {
            'trace_id': trace_id, 'label': value, 'source': 'human_batch_confirmation',
            'evidence': evidence, 'ts': datetime.now(timezone.utc).isoformat(),
            'label_id': str(uuid4())})
        saved += 1
    if trace_id not in snap['label_notes'] or note != snap['label_notes'][trace_id]:
        _state.append_jsonl(_state.state_path('hw4_label_notes.jsonl'), {
            'trace_id': trace_id, 'note': note, 'ts': datetime.now(timezone.utc).isoformat()})
    return {'saved': saved, 'kept_existing': len(modes) - saved}


def save_label(data: dict[str, Any], sessions: dict[str, dict[str, Any]]) -> None:
    snap = snapshot()
    if not isinstance(data, dict):
        raise ValueError('Invalid judgment')
    trace, mode = data.get('trace_id'), data.get('mode')
    selected = {e.get('trace_id'): e.get('session_id') for e in snap['selected']}
    modes = {m.get('name'): m for m in snap['modes'] if isinstance(m, dict)}
    if (trace not in selected or selected[trace] not in sessions
        or trace not in sessions[selected[trace]].get('trace_ids', [])
        or snap['reviews'].get(selected[trace], {}).get('status') not in ('failure', 'no_failure')
        or snap['reviews'].get(selected[trace], {}).get('unusable') is not False
        or mode not in modes or modes[mode].get('status') != 'final'
        or not re.fullmatch(r'[a-z][a-z0-9_]*', mode or '')
        or type(data.get('label')) is not int or data['label'] not in (0, 1)
        or data.get('confirmed') is not True or not isinstance(data.get('evidence'), str)):
        raise ValueError('Select a reviewed trace and final mode, resolve any unsure earlier review, then explicitly confirm a present or absent judgment')
    # Only a human-confirmed request reaches Langfuse. A failed write is not
    # presented as a locally completed judgment.
    write_label_score(trace, mode, data['label'], comment=data['evidence'].strip() or None)
    _state.append_jsonl(_state.state_path('labels', mode + '.jsonl'), {
        'trace_id': trace, 'label': data['label'], 'source': 'human',
        'evidence': data['evidence'].strip(), 'ts': datetime.now(timezone.utc).isoformat(),
        'label_id': str(uuid4())})


def save_remaining_absent(data: dict[str, Any], sessions: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Save a reviewer's explicit absent judgment for every still-unlabeled final mode."""
    snap = snapshot()
    if not isinstance(data, dict):
        raise ValueError('Invalid bulk judgment')
    trace_id = data.get('trace_id')
    selected = {e['trace_id']: e['session_id'] for e in snap['selected']}
    modes = [m['name'] for m in snap['modes'] if m.get('status') == 'final']
    session_id = selected.get(trace_id)
    review = snap['reviews'].get(session_id, {})
    if (session_id is None or session_id not in sessions
        or trace_id not in sessions[session_id].get('trace_ids', [])
        or review.get('status') not in ('failure', 'no_failure')
        or review.get('unusable') is not False
        or not modes or len(modes) != len(snap['modes'])
        or data.get('mode_names') != modes or data.get('confirmed') is not True):
        raise ValueError('Select a reviewed trace and explicitly confirm all remaining final modes absent')
    saved = 0
    for mode in modes:
        existing = snap['labels'].get(mode, {}).get(trace_id)
        if existing is not None:
            continue
        evidence = 'Human confirmed this final mode absent for the selected trace.'
        write_label_score(trace_id, mode, 0, comment=evidence)
        _state.append_jsonl(_state.state_path('labels', mode + '.jsonl'), {
            'trace_id': trace_id, 'label': 0, 'source': 'human_bulk_confirmation',
            'evidence': evidence, 'ts': datetime.now(timezone.utc).isoformat(),
            'label_id': str(uuid4())})
        saved += 1
    return {'saved': saved, 'skipped_existing': len(modes) - saved}


def review_suggestion(data: dict[str, Any]) -> None:
    snap = snapshot()
    suggestions = snap['suggestions'] if isinstance(snap['suggestions'], list) else []
    if (not isinstance(data, dict) or data.get('decision') not in ('accept', 'reject')
        or not any(s.get('id') == data.get('id') for s in suggestions if isinstance(s, dict))
        or not isinstance(data.get('note'), str)):
        raise ValueError('Invalid suggestion review')
    _state.append_jsonl(_state.state_path('hw4_suggestion_reviews.jsonl'), {
        'id': data['id'], 'decision': data['decision'], 'note': data['note'].strip(),
        'ts': datetime.now(timezone.utc).isoformat()})
