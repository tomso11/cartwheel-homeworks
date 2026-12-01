"""Human review of draft taxonomy examples, separate from final trace labels."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from analysis.helpers import _state
from analysis.review_app import hw4

DECISIONS = 'hw4_candidate_decisions.jsonl'
FIELDS = (
    ('supporting_reviews', 'proposed fit'),
    ('close_negative_candidates', 'proposed non-example'),
    ('needs_review', 'needs review'),
)


def snapshot() -> dict[str, Any]:
    patterns = _state.read_json(_state.state_path('patterns.json'), {'modes': []})
    reviews = hw4.read_reviews()
    cases: dict[tuple[str, str], dict[str, Any]] = {}
    for mode in patterns.get('modes', []):
        for field, proposal in FIELDS:
            for ref in mode.get(field, []):
                key = (mode['name'], ref['trace_id'])
                cases[key] = {
                    'mode': mode['name'],
                    'definition': mode.get('definition', ''),
                    'boundary': mode.get('boundary', ''),
                    'requirement_ids': mode.get('requirement_ids', []),
                    'proposal': proposal,
                    'proposal_reason': ref.get('proposal_reason', ''),
                    'batch': ref.get('batch', ''),
                    'number': ref.get('number'),
                    'session_id': ref['session_id'],
                    'trace_id': ref['trace_id'],
                    'evidence_trace_ids': ref.get('evidence_trace_ids', [ref['trace_id']]),
                    'review': reviews.get(ref['session_id'], {}),
                }
    decisions = {
        (row['mode'], row['trace_id']): row
        for row in _state.read_jsonl(_state.state_path(DECISIONS))
        if row.get('mode') and row.get('trace_id')
    }
    items = list(cases.values())
    for case in items:
        case['decision'] = decisions.get((case['mode'], case['trace_id']))
    return {'cases': items}


def save_decision(data: dict[str, Any]) -> None:
    if not isinstance(data, dict):
        raise ValueError('Invalid candidate decision')
    mode, trace_id = data.get('mode'), data.get('trace_id')
    valid = {(c['mode'], c['trace_id']) for c in snapshot()['cases']}
    if (
        (mode, trace_id) not in valid
        or data.get('decision') not in ('fits', 'does_not_fit', 'needs_revision')
        or not isinstance(data.get('note'), str)
        or (data['decision'] == 'needs_revision' and not data['note'].strip())
    ):
        raise ValueError('Choose a draft case, a decision, and a note for revisions')
    _state.append_jsonl(_state.state_path(DECISIONS), {
        'mode': mode, 'trace_id': trace_id, 'decision': data['decision'],
        'note': data['note'].strip(), 'source': 'human',
        'ts': datetime.now(timezone.utc).isoformat(),
    })
