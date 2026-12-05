"""청킹 프로파일 영속화 테스트"""

from app.core.chunker_profiles import ProfileStore
from app.models.chunking import ChunkingProfileCreate


def test_custom_profile_and_default_survive_restart(tmp_path):
    path = tmp_path / "profiles.json"
    store = ProfileStore(path=path)
    a = store.create_profile(ChunkingProfileCreate(name="faq", strategy="fixed", chunk_size=400, chunk_overlap=50))
    b = store.create_profile(ChunkingProfileCreate(name="manual", strategy="fixed", chunk_size=1200, chunk_overlap=100))
    assert a.id != b.id
    store.set_default(b.id)

    reloaded = ProfileStore(path=path)
    assert reloaded.get_by_name("faq") is not None
    assert reloaded.get_default().id == b.id
    assert sum(p.is_default for p in reloaded.list_profiles()) == 1


def test_without_path_is_memory_only(tmp_path):
    store = ProfileStore()
    store.create_profile(ChunkingProfileCreate(name="x", strategy="fixed", chunk_size=500, chunk_overlap=50))
    assert list(tmp_path.iterdir()) == []
