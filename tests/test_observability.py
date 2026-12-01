"""Offline authentication tests for the Homework 2 HTTP endpoint."""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from server import app as server_app


@pytest.fixture(autouse=True)
def isolated_sessions(tmp_path, monkeypatch):
    """Keep session state and the SQLite chat history out of the repository."""
    server_app._SESSIONS.clear()
    monkeypatch.setattr(server_app, "SESSIONS_DB", tmp_path / "sessions.db")
    yield
    server_app._SESSIONS.clear()


def test_create_session_rejects_mismatched_database_role(world) -> None:
    with pytest.raises(HTTPException) as exc_info:
        server_app.create_session(server_app.SessionCreate(user_id=1, role="merchant"))

    assert exc_info.value.status_code == 403


def test_token_cannot_authorize_a_different_session(world) -> None:
    first = server_app.create_session(server_app.SessionCreate(user_id=1, role="shopper"))
    second = server_app.create_session(server_app.SessionCreate(user_id=2, role="shopper"))

    with pytest.raises(HTTPException) as exc_info:
        server_app._authorize(second["session_id"], f"Bearer {first['token']}")

    assert exc_info.value.status_code == 403
