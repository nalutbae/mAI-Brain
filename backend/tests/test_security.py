"""접근 제어와 업로드 파일명 검증 테스트.

외부 서비스(Qdrant, LLM) 없이 실행된다. TestClient를 컨텍스트 매니저 없이 써서
lifespan(Qdrant 연결 대기)을 건너뛴다.
"""

import io

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("USERS_DB_PATH", str(tmp_path / "users.db"))
    monkeypatch.setenv("MAI_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("ADMIN_USERNAME", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "test-admin-pass")

    from app.models import user as user_module

    if hasattr(user_module, "_user_store"):
        monkeypatch.setattr(user_module, "_user_store", None)

    from app.main import app

    return TestClient(app)


def _login(client: TestClient, username: str, password: str) -> None:
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, res.text


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/api/documents"),
        ("delete", "/api/documents/doc-1"),
        ("get", "/api/sessions"),
        ("get", "/api/settings/providers/llm"),
        ("put", "/api/service-chat/config"),
        ("get", "/api/widget"),
        ("get", "/api/prompts"),
        ("get", "/api/workspaces"),
        ("get", "/api/chat/history/some-session"),
    ],
)
def test_protected_endpoints_require_login(client, method, path):
    res = getattr(client, method)(path) if method != "put" else client.put(path, json={})
    assert res.status_code == 401, f"{method.upper()} {path} -> {res.status_code}"


def test_public_endpoints_stay_open(client):
    assert client.get("/health").status_code == 200
    assert client.get("/api/service-chat/config").status_code == 200


def test_regular_user_cannot_write_admin_resources(client):
    res = client.post(
        "/api/auth/register",
        json={"username": "alice", "password": "alice-pass-123"},
    )
    assert res.status_code == 201, res.text

    assert client.put("/api/service-chat/config", json={}).status_code == 403
    assert client.delete("/api/documents/doc-1").status_code == 403
    assert client.post("/api/workspaces", json={"name": "x"}).status_code == 403


def test_admin_can_reach_admin_endpoints(client):
    _login(client, "admin", "test-admin-pass")
    assert client.get("/api/widget").status_code == 200


def test_upload_filename_cannot_escape_upload_dir(client, tmp_path):
    _login(client, "admin", "test-admin-pass")

    from app.api import documents

    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(exist_ok=True)

    class _Fake:
        filename = "../../escaped.txt"
        file = io.BytesIO(b"hello")

    saved = documents._save_upload(_Fake(), upload_dir)
    assert saved.parent == upload_dir.resolve()
    assert saved.name == "escaped.txt"
    assert not (tmp_path / "escaped.txt").exists()


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("../../etc/passwd", "passwd"),
        ("..\\..\\win.ini", "win.ini"),
        ("보고서 2026.pdf", "보고서 2026.pdf"),
        (None, "unknown"),
        ("..", "unknown"),
    ],
)
def test_safe_filename(raw, expected):
    from app.api.documents import _safe_filename

    assert _safe_filename(raw) == expected


def test_agent_file_download_is_confined(client, tmp_path, monkeypatch):
    from app.api import agent_files

    export_dir = tmp_path / "exports"
    export_dir.mkdir()
    (export_dir / "report.md").write_text("ok")
    (tmp_path / "secret.txt").write_text("nope")
    monkeypatch.setattr(agent_files.agent_tools, "SAVE_DIR", str(export_dir))

    assert client.get("/api/agent/files/report.md").status_code == 401

    _login(client, "admin", "test-admin-pass")
    res = client.get("/api/agent/files/report.md")
    assert res.status_code == 200 and res.text == "ok"
    assert client.get("/api/agent/files/..%2Fsecret.txt").status_code == 404


def test_save_file_tool_stays_in_export_dir(tmp_path, monkeypatch):
    from app.core.agent_tools import tools

    monkeypatch.setattr(tools, "SAVE_DIR", str(tmp_path / "exports"))
    for requested in ["../../etc/cron.d/evil", "/tmp/x.sh", "notes.md", "..\\..\\a.py"]:
        path = tools._resolve_export_path(requested)
        assert path.parent == (tmp_path / "exports").resolve()
        assert path.suffix in {".txt", ".md", ".json", ".csv"}


def test_vector_db_backends_have_settings():
    """Chroma/PGVector 백엔드가 참조하는 설정 필드가 모두 정의되어 있어야 한다."""
    import re
    from pathlib import Path

    from app.config import Settings

    source = (Path(__file__).resolve().parent.parent / "app/core/vectordb.py").read_text()
    used = set(re.findall(r"settings\.([a-z_]+)", source))
    missing = used - set(Settings.model_fields)
    assert not missing, f"Settings에 없는 필드: {missing}"


def test_evaluation_export_route_not_shadowed():
    from app.main import app

    paths = [r.path for r in app.routes if getattr(r, "path", "").startswith("/api/evaluation/results")]
    assert paths.index("/api/evaluation/results/export") < paths.index("/api/evaluation/results/{eval_id}")
