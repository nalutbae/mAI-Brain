"""QdrantVectorDB(VectorDBProvider) 통합 테스트.

실행 중인 Qdrant가 필요하다: uv run pytest -m integration
실제 데이터를 건드리지 않도록 테스트마다 임시 컬렉션을 만든다.
"""

import uuid

import pytest

from app.core.vectordb import QdrantVectorDB

pytestmark = pytest.mark.integration

DIM = 8


def _point(pid: int, source: str, value: float) -> dict:
    return {
        "id": pid,
        "vector": {"dense": [value] * DIM, "sparse": {"테스트": 0.5, f"tok{pid}": 0.3}},
        "payload": {
            "source": source,
            "document_id": f"doc-{source}",
            "text": f"{source} chunk {pid}",
            "chunk_index": pid,
        },
    }


@pytest.fixture
def vdb():
    db = QdrantVectorDB()
    db._collection_name = f"mai_brain_test_{uuid.uuid4().hex[:8]}"
    yield db
    db.delete_collection(db._collection_name)


def test_create_and_delete_collection(vdb):
    assert not vdb.collection_exists()
    vdb.create_collection(dim=DIM)
    assert vdb.collection_exists()
    vdb.create_collection(dim=DIM)  # 중복 생성은 무시

    other = f"{vdb.collection_name}_ws"
    vdb.create_collection(dim=DIM, collection_name=other)
    assert vdb.collection_exists(other)
    assert vdb.delete_collection(other)
    assert not vdb.collection_exists(other)
    assert vdb.delete_collection(other)  # 없어도 성공


def test_upsert_search_and_delete_by_source(vdb):
    vdb.create_collection(dim=DIM)
    vdb.upsert([_point(1, "a.txt", 0.1), _point(2, "a.txt", 0.2), _point(3, "b.txt", 0.9)])

    hits = vdb.search(query_dense=[0.9] * DIM, limit=3)
    assert len(hits) == 3
    assert {h.payload["source"] for h in hits} == {"a.txt", "b.txt"}

    hybrid = vdb.search(query_dense=[0.9] * DIM, query_sparse={"테스트": 1.0}, limit=2)
    assert len(hybrid) == 2

    vdb.delete_by_source("a.txt")
    remaining = vdb.search(query_dense=[0.9] * DIM, limit=10)
    assert {h.payload["source"] for h in remaining} == {"b.txt"}


def test_health_check(vdb):
    assert vdb.health_check()


def test_copy_and_delete_by_document(vdb):
    vdb.create_collection(dim=DIM)
    vdb.upsert([_point(1, "a.txt", 0.1), _point(2, "a.txt", 0.2), _point(3, "b.txt", 0.9)])

    ws = f"{vdb.collection_name}_ws"
    vdb.create_collection(dim=DIM, collection_name=ws)
    try:
        assert vdb.copy_document("doc-a.txt", ws) == 2
        hits = vdb.search(query_dense=[0.1] * DIM, query_sparse={"테스트": 1.0}, limit=10, collection_name=ws)
        assert {h.payload["source"] for h in hits} == {"a.txt"}

        assert vdb.delete_by_document("doc-a.txt", ws) == 2
        assert vdb.search(query_dense=[0.1] * DIM, limit=10, collection_name=ws) == []
        # 원본 컬렉션은 그대로
        assert len(vdb.search(query_dense=[0.1] * DIM, limit=10)) == 3
        assert vdb.delete_by_document("doc-a.txt", "no_such_collection") == 0

        chunks = vdb.get_document_chunks("doc-a.txt", limit=1)
        assert [c["chunk_index"] for c in chunks] == [1]
    finally:
        vdb.delete_collection(ws)
