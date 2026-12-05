"""대화 세션 소유권 테스트: 다른 사용자의 세션을 보거나 이어갈 수 없어야 한다"""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.core import session_store as ss
from app.core.auth_jwt import get_current_user, require_chat_access
from app.main import app


@pytest.fixture
def env(tmp_path, monkeypatch):
    store = ss.SessionStore(db_path=tmp_path / "sessions.db")
    monkeypatch.setattr(ss, "get_session_store", lambda: store)
    for mod in ("app.api.sessions", "app.api.chat", "app.api.chat_stream", "app.api.context"):
        monkeypatch.setattr(f"{mod}.get_session_store", lambda: store, raising=False)
    current = {"user": {"id": "alice", "username": "alice", "role": "user", "is_active": True}}
    app.dependency_overrides[get_current_user] = lambda: current["user"]
    app.dependency_overrides[require_chat_access] = lambda: current["user"]
    yield store, current, TestClient(app)
    app.dependency_overrides.clear()


def test_users_only_see_their_own_sessions(env):
    store, current, client = env
    mine = store.create_session(title="mine", user_id="alice")
    theirs = store.create_session(title="theirs", user_id="bob")

    listed = client.get("/api/sessions").json()
    assert [s["title"] for s in listed["sessions"]] == ["mine"]
    assert listed["total"] == 1

    assert client.get(f"/api/sessions/{mine['session_id']}").status_code == 200
    for path in (
        f"/api/sessions/{theirs['session_id']}",
        f"/api/sessions/{theirs['session_id']}/export",
        f"/api/chat/history/{theirs['session_id']}",
        f"/api/context/pins/{theirs['session_id']}",
    ):
        assert client.get(path).status_code == 404, path
    assert client.delete(f"/api/sessions/{theirs['session_id']}").status_code == 404
    assert store.get_session(theirs["session_id"]) is not None


def test_admin_sees_everything(env):
    store, current, client = env
    store.create_session(title="a", user_id="alice")
    store.create_session(title="b", user_id="bob")
    current["user"] = {"id": "root", "username": "root", "role": "admin", "is_active": True}
    assert client.get("/api/sessions?all_users=true").json()["total"] == 2
    assert client.get("/api/sessions").json()["total"] == 0


def test_cannot_continue_someone_elses_session(env):
    store, current, client = env
    theirs = store.create_session(title="theirs", user_id="bob")
    resp = client.post("/api/chat", json={"question": "hi", "mode": "creative", "session_id": theirs["session_id"]})
    assert resp.status_code == 404


def test_access_rules():
    anon = {"user_id": None}
    owned = {"user_id": "bob"}
    alice = {"id": "alice", "role": "user"}
    admin = {"id": "x", "role": "admin"}
    assert ss.can_continue_session(anon, None)
    assert not ss.can_access_session(anon, alice)
    assert ss.can_access_session(anon, admin)
    assert not ss.can_continue_session(owned, alice)
    assert not ss.can_continue_session(owned, None)


def test_legacy_db_is_migrated(tmp_path):
    db = tmp_path / "old.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE sessions (session_id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)")
        conn.execute("INSERT INTO sessions VALUES ('s1', 'old', 't', 't')")
    store = ss.SessionStore(db_path=db)
    assert store.get_session("s1")["user_id"] is None
    store.create_session(title="new", user_id="alice")
    assert store.count_sessions(user_id="alice") == 1
