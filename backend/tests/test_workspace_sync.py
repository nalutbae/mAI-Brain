"""워크스페이스 컬렉션 벡터 동기화 테스트 (가짜 벡터 DB 사용)"""

from collections import defaultdict

import pytest

from app.config import get_settings
from app.core import workspace as ws_mod
from app.models.workspace import WorkspaceCreate

DEFAULT = get_settings().qdrant_collection_name


class FakeVDB:
    """컬렉션 → {document_id: [point...]}"""

    def __init__(self):
        self.collections: dict[str, dict[str, list]] = defaultdict(dict)
        self.collections[DEFAULT]  # 기본 컬렉션
        self.fail_copy_once = False

    def collection_exists(self, name=None):
        return (name or DEFAULT) in self.collections

    def create_collection(self, dim=0, collection_name=None):
        self.collections[collection_name or DEFAULT]

    def delete_collection(self, name):
        self.collections.pop(name, None)
        return True

    def delete_by_document(self, doc_id, name=None):
        return len(self.collections.get(name or DEFAULT, {}).pop(doc_id, []))

    def copy_document(self, doc_id, target, source=None):
        if self.fail_copy_once:
            self.fail_copy_once = False
            raise RuntimeError("dimension mismatch")
        pts = list(self.collections[source or DEFAULT].get(doc_id, []))
        if pts:
            self.collections[target][doc_id] = pts
        return len(pts)

    def index(self, doc_id, n):
        self.collections[DEFAULT][doc_id] = [f"{doc_id}-{i}" for i in range(n)]


@pytest.fixture
def env(tmp_path, monkeypatch):
    vdb = FakeVDB()
    monkeypatch.setattr("app.core.vectordb.get_vector_db", lambda *a, **k: vdb)
    monkeypatch.setattr(
        "app.core.embedding.get_embedding_provider",
        lambda: (_ for _ in ()).throw(RuntimeError("no embedding in tests")),
    )
    store = ws_mod.WorkspaceStore(data_dir=tmp_path)
    ws = store.create_workspace(WorkspaceCreate(name="법무팀"))
    return store, vdb, ws


def test_assign_copies_vectors(env):
    store, vdb, ws = env
    vdb.index("d1", 3)
    vdb.index("d2", 2)
    store.assign_documents(ws.id, ["d1"])
    assert vdb.collections[ws.vector_collection] == {"d1": ["d1-0", "d1-1", "d1-2"]}


def test_unassign_deletes_vectors(env):
    store, vdb, ws = env
    vdb.index("d1", 3)
    store.assign_documents(ws.id, ["d1"])
    store.unassign_documents(ws.id, ["d1"])
    assert vdb.collections[ws.vector_collection] == {}
    assert vdb.collections[DEFAULT]["d1"]  # 기본 컬렉션은 유지


def test_reindex_recopies(env):
    store, vdb, ws = env
    vdb.index("d1", 3)
    store.assign_documents(ws.id, ["d1"])
    vdb.index("d1", 1)  # 재인덱싱으로 청크 수가 줄어듦
    store.on_document_indexed("d1")
    assert vdb.collections[ws.vector_collection]["d1"] == ["d1-0"]


def test_document_deleted_removed_everywhere(env):
    store, vdb, ws = env
    vdb.index("d1", 2)
    store.assign_documents(ws.id, ["d1"])
    store.on_document_deleted("d1")
    assert store.get_workspace(ws.id).document_ids == []
    assert "d1" not in vdb.collections[ws.vector_collection]


def test_copy_failure_rebuilds_collection(env):
    store, vdb, ws = env
    vdb.index("d1", 2)
    vdb.index("d2", 1)
    store.assign_documents(ws.id, ["d1"])
    vdb.fail_copy_once = True
    store.assign_documents(ws.id, ["d2"])
    assert set(vdb.collections[ws.vector_collection]) == {"d1", "d2"}


def test_sync_rebuilds_and_default_is_noop(env):
    store, vdb, ws = env
    vdb.index("d1", 2)
    store.get_workspace(ws.id).document_ids.append("d1")  # 0.2.0 이전처럼 메타데이터만 있음
    assert store.sync_workspace(ws.id) == 2
    assert store.sync_workspace("default") == 0
    assert store.sync_workspace("missing") is None
    store.assign_documents("default", ["d1"])  # 기본 워크스페이스는 복사하지 않음
    assert list(vdb.collections[DEFAULT]) == ["d1"]
