"""Offline checks for the eight-switch structured labeling workflow."""
from __future__ import annotations

from analysis.helpers import _state
from analysis.review_app import hw4_labels


def test_complete_label_set_preserves_saved_judgments_and_retries(tmp_path, monkeypatch):
    monkeypatch.setenv('CARTWHEEL_ANALYSIS_STATE', str(tmp_path))
    trace_id, session_id = 'c' * 32, 'session-3'
    modes = [{'name': 'mode_one', 'status': 'final'}, {'name': 'mode_two', 'status': 'final'}]
    _state.append_jsonl(_state.state_path('labels', 'mode_one.jsonl'), {
        'trace_id': trace_id, 'label': 1, 'source': 'human', 'evidence': 'Earlier saved judgment'})

    def snapshot():
        return {
            'selected': [{'trace_id': trace_id, 'session_id': session_id}],
            'modes': modes,
            'reviews': {session_id: {'status': 'failure', 'unusable': False}},
            'labels': {mode['name']: {
                row['trace_id']: row for row in _state.read_jsonl(
                    _state.state_path('labels', mode['name'] + '.jsonl'))
            } for mode in modes},
            'label_notes': {row['trace_id']: row['note'] for row in _state.read_jsonl(
                _state.state_path('hw4_label_notes.jsonl'))},
        }

    writes = []
    monkeypatch.setattr(hw4_labels, 'snapshot', snapshot)
    monkeypatch.setattr(hw4_labels, 'write_label_score', lambda *args, **kwargs: writes.append((args, kwargs)))
    payload = {'trace_id': trace_id, 'judgments': {'mode_one': 1, 'mode_two': 0},
               'note': 'I checked the selected turn.', 'confirmed': True}
    sessions = {session_id: {'trace_ids': [trace_id]}}
    assert hw4_labels.save_judgments(payload, sessions) == {'saved': 1, 'kept_existing': 1}
    assert writes[0][0] == (trace_id, 'mode_two', 0)
    assert snapshot()['label_notes'][trace_id] == 'I checked the selected turn.'
    assert hw4_labels.save_judgments(payload, sessions) == {'saved': 0, 'kept_existing': 2}
    assert len(writes) == 1
    assert len(_state.read_jsonl(_state.state_path('hw4_label_notes.jsonl'))) == 1


def test_complete_label_set_rejects_missing_mode(tmp_path, monkeypatch):
    monkeypatch.setenv('CARTWHEEL_ANALYSIS_STATE', str(tmp_path))
    monkeypatch.setattr(hw4_labels, 'snapshot', lambda: {
        'selected': [{'trace_id': 'd' * 32, 'session_id': 'session-4'}],
        'modes': [{'name': 'mode_one', 'status': 'final'}, {'name': 'mode_two', 'status': 'final'}],
        'reviews': {'session-4': {'status': 'failure', 'unusable': False}},
        'labels': {}, 'label_notes': {},
    })
    try:
        hw4_labels.save_judgments({'trace_id': 'd' * 32, 'judgments': {'mode_one': 1},
                                   'note': '', 'confirmed': True},
                                  {'session-4': {'trace_ids': ['d' * 32]}})
    except ValueError as exc:
        assert 'every final mode' in str(exc)
    else:
        raise AssertionError('Incomplete judgment set was accepted')


def test_empty_comment_is_saved_as_an_explicit_choice(tmp_path, monkeypatch):
    monkeypatch.setenv('CARTWHEEL_ANALYSIS_STATE', str(tmp_path))
    trace_id, session_id = 'e' * 32, 'session-5'
    monkeypatch.setattr(hw4_labels, 'snapshot', lambda: {
        'selected': [{'trace_id': trace_id, 'session_id': session_id}],
        'modes': [{'name': 'mode_one', 'status': 'final'}],
        'reviews': {session_id: {'status': 'no_failure', 'unusable': False,
                                'note': 'Earlier comment'}},
        'labels': {'mode_one': {}}, 'label_notes': {},
    })
    monkeypatch.setattr(hw4_labels, 'write_label_score', lambda *args, **kwargs: None)
    hw4_labels.save_judgments({'trace_id': trace_id, 'judgments': {'mode_one': 0},
                               'note': '', 'confirmed': True},
                              {session_id: {'trace_ids': [trace_id]}})
    rows = _state.read_jsonl(_state.state_path('hw4_label_notes.jsonl'))
    assert len(rows) == 1
    assert rows[0]['trace_id'] == trace_id and rows[0]['note'] == ''
