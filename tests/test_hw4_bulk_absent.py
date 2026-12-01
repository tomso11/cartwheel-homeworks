"""Offline checks for explicit bulk-absent HW4 judgments."""

from __future__ import annotations

from analysis.helpers import _state
from analysis.review_app import hw4_labels


def test_bulk_absent_preserves_present_judgment_and_is_retry_safe(tmp_path, monkeypatch):
    monkeypatch.setenv('CARTWHEEL_ANALYSIS_STATE', str(tmp_path))
    trace_id, session_id = 'a' * 32, 'session-1'
    modes = [{'name': 'mode_one', 'status': 'final'}, {'name': 'mode_two', 'status': 'final'}]
    _state.append_jsonl(_state.state_path('labels', 'mode_one.jsonl'), {
        'trace_id': trace_id, 'label': 1, 'source': 'human', 'evidence': 'Observed failure',
    })

    def snapshot():
        return {
            'selected': [{'trace_id': trace_id, 'session_id': session_id}],
            'modes': modes,
            'reviews': {session_id: {'status': 'failure', 'unusable': False}},
            'labels': {
                mode['name']: {
                    row['trace_id']: row
                    for row in _state.read_jsonl(_state.state_path('labels', mode['name'] + '.jsonl'))
                } for mode in modes
            },
        }

    writes = []
    monkeypatch.setattr(hw4_labels, 'snapshot', snapshot)
    monkeypatch.setattr(hw4_labels, 'write_label_score', lambda *args, **kwargs: writes.append((args, kwargs)))
    payload = {'trace_id': trace_id, 'mode_names': ['mode_one', 'mode_two'], 'confirmed': True}
    sessions = {session_id: {'trace_ids': [trace_id]}}

    result = hw4_labels.save_remaining_absent(payload, sessions)
    assert result == {'saved': 1, 'skipped_existing': 1}
    assert writes[0][0] == (trace_id, 'mode_two', 0)
    assert _state.read_jsonl(_state.state_path('labels', 'mode_one.jsonl'))[0]['label'] == 1
    assert _state.read_jsonl(_state.state_path('labels', 'mode_two.jsonl'))[0]['label'] == 0

    assert hw4_labels.save_remaining_absent(payload, sessions) == {'saved': 0, 'skipped_existing': 2}
    assert len(writes) == 1


def test_bulk_absent_requires_explicit_confirmation(tmp_path, monkeypatch):
    monkeypatch.setenv('CARTWHEEL_ANALYSIS_STATE', str(tmp_path))
    monkeypatch.setattr(hw4_labels, 'snapshot', lambda: {
        'selected': [{'trace_id': 'b' * 32, 'session_id': 'session-2'}],
        'modes': [{'name': 'mode_one', 'status': 'final'}],
        'reviews': {'session-2': {'status': 'no_failure', 'unusable': False}},
        'labels': {'mode_one': {}},
    })
    payload = {'trace_id': 'b' * 32, 'mode_names': ['mode_one'], 'confirmed': False}
    try:
        hw4_labels.save_remaining_absent(payload, {'session-2': {'trace_ids': ['b' * 32]}})
    except ValueError as exc:
        assert 'explicitly confirm' in str(exc)
    else:
        raise AssertionError('Unconfirmed bulk judgment was accepted')
