"""mAI-Brain AI 챗봇 — 인덱싱 파이프라인

문서 파일 → 텍스트 추출 → 청킹 → 임베딩 → 벡터 DB upsert 전체 파이프라인.

핵심 설계:
- index_document(): 단일 파일 인덱싱 (재업로드 시 기존 포인트 삭제 후 재삽입)
- index_directory(): 디렉토리 내 지원 파일 일괄 인덱싱
- 인덱싱 진행 상태 로깅
- VectorDBProvider를 통해 Qdrant/Chroma/PGVector 전환 가능
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.config import get_settings
from app.core.embedding import EmbeddingProvider, EmbeddingResult, get_embedding_provider
from app.core.vectordb import VectorDBProvider, get_vector_db
from app.ingestion.chunker import Chunk, chunk_text
from app.ingestion.parser import ExtractResult, extract_text
from app.core.chunker_profiles import chunk_with_profile, get_profile_store
from app.models.document import IndexResult, IndexingStatus

logger = logging.getLogger(__name__)

# 지원 파일 확장자
SUPPORTED_EXTENSIONS = {
    ".pdf", ".epub", ".txt", ".md", ".markdown",
    ".docx", ".doc",
    ".hwp",
    ".xlsx", ".xls",
    ".csv",
}


# ---------------------------------------------------------------------------
# 인덱싱 상태 추적 (인메모리)
# ---------------------------------------------------------------------------

class IndexingTracker:
    """인메모리 인덱싱 상태 추적기.

    MVP에서는 인메모리 딕셔너리로 상태를 관리.
    P1에서 SQLite/Redis 등 영속 스토리지로 교체 가능.
    """

    def __init__(self) -> None:
        # document_id → 상태 정보 딕셔너리
        self._states: dict[str, dict] = {}

    def start(self, document_id: str, filename: str) -> None:
        """인덱싱 시작 상태 기록"""
        self._states[document_id] = {
            "document_id": document_id,
            "filename": filename,
            "status": IndexingStatus.INDEXING,
            "total_chunks": None,
            "error": None,
            "created_at": datetime.now(timezone.utc),
            "completed_at": None,
        }

    def complete(self, document_id: str, total_chunks: int) -> None:
        """인덱싱 완료 상태 기록"""
        if document_id in self._states:
            self._states[document_id].update({
                "status": IndexingStatus.COMPLETED,
                "total_chunks": total_chunks,
                "completed_at": datetime.now(timezone.utc),
            })

    def fail(self, document_id: str, error: str) -> None:
        """인덱싱 실패 상태 기록"""
        if document_id in self._states:
            self._states[document_id].update({
                "status": IndexingStatus.FAILED,
                "error": error,
            })

    def get(self, document_id: str) -> Optional[dict]:
        """특정 문서의 인덱싱 상태 조회"""
        return self._states.get(document_id)

    def list_all(self) -> list[dict]:
        """전체 문서 상태 목록 반환"""
        return list(self._states.values())

    def delete(self, document_id: str) -> bool:
        """문서 삭제

        Returns:
            bool: 삭제 성공 여부
        """
        if document_id in self._states:
            del self._states[document_id]
            return True
        return False


# 전역 인스턴스
_tracker: Optional[IndexingTracker] = None


def get_tracker() -> IndexingTracker:
    """IndexingTracker 싱글톤 반환"""
    global _tracker
    if _tracker is None:
        _tracker = IndexingTracker()
    return _tracker


# ---------------------------------------------------------------------------
# 핵심 인덱싱 로직
# ---------------------------------------------------------------------------

def index_document(
    file_path: str,
    embedding_provider: Optional[EmbeddingProvider] = None,
    vdb: Optional[VectorDBProvider] = None,
    tracker: Optional[IndexingTracker] = None,
    profile_name: Optional[str] = None,
) -> IndexResult:
    """단일 문서 인덱싱.

    파이프라인: extract_text → chunk_text → encode → vdb.upsert

    동일 파일 재업로드 시:
    1. 기존 포인트를 source(파일명) 기준으로 삭제
    2. 새 포인트를 삽입

    Args:
        file_path: 인덱싱할 파일 경로
        embedding_provider: 임베딩 제공자 (None이면 기본 인스턴스)
        vdb: 벡터 DB 프로바이더 (None이면 기본 인스턴스)
        tracker: 상태 추적기 (None이면 기본 인스턴스)
        profile_name: 청킹 프로파일 이름 (None이면 기본 설정 사용)

    Returns:
        IndexResult: 인덱싱 결과
    """
    path = Path(file_path)
    filename = path.name
    document_id = _generate_document_id(filename)
    _tracker = tracker or get_tracker()
    _vdb = vdb or get_vector_db()
    _embedding = embedding_provider or get_embedding_provider()

    _tracker.start(document_id, filename)
    logger.info("인덱싱 시작: %s (document_id=%s)", filename, document_id)

    try:
        # 1. 텍스트 추출
        logger.info("  [1/4] 텍스트 추출: %s", filename)
        extracted: ExtractResult = extract_text(file_path)

        # 2. 청킹 (프로파일 기반)
        # 프로파일: 이름을 주면 그 프로파일, 아니면 관리자가 기본으로 지정한 프로파일.
        # 내장 general 프로파일이 기본이면 CHUNK_SIZE/CHUNK_OVERLAP 설정을 따른다.
        profile = None
        profile_store = get_profile_store()
        if profile_name:
            profile = profile_store.get_by_name(profile_name)
        else:
            try:
                default_profile = profile_store.get_default()
                if default_profile.id != "builtin_general":
                    profile = default_profile
            except ValueError:
                profile = None

        if profile:
            logger.info(
                "  [2/4] 청킹: profile=%s, strategy=%s, chunk_size=%d",
                profile.name, profile.strategy, profile.chunk_size,
            )
            chunks: list[Chunk] = chunk_with_profile(
                extracted.text,
                extracted.metadata,
                profile=profile,
            )
        else:
            settings = get_settings()
            logger.info("  [2/4] 청킹: 기본 설정, chunk_size=%d, overlap=%d", settings.chunk_size, settings.chunk_overlap)
            chunks: list[Chunk] = chunk_text(
                extracted.text,
                extracted.metadata,
                chunk_size=settings.chunk_size,
                chunk_overlap=settings.chunk_overlap,
            )

        if not chunks:
            logger.warning("  청크가 생성되지 않음: %s", filename)
            _tracker.complete(document_id, 0)
            return IndexResult(
                document_id=document_id,
                filename=filename,
                status=IndexingStatus.COMPLETED,
                total_chunks=0,
            )

        logger.info("  청크 %d개 생성", len(chunks))

        # 3. 임베딩 (배치 처리)
        logger.info("  [3/4] 임베딩: %d 청크", len(chunks))
        texts = [c.text for c in chunks]
        embedding_result: EmbeddingResult = _embedding.encode(texts)

        # 4. 벡터 DB upsert
        logger.info("  [4/4] 벡터 DB upsert (%s)", type(_vdb).__name__)

        # 컬렉션 존재 확인 (delete_by_source보다 먼저!)
        _vdb.create_collection(dim=embedding_result.dim)

        # 동일 파일 기존 포인트 삭제 (재업로드)
        _vdb.delete_by_source(filename)

        # 포인트 생성
        points = _build_points(
            document_id=document_id,
            chunks=chunks,
            embedding_result=embedding_result,
        )

        _vdb.upsert(points)

        # 완료
        _tracker.complete(document_id, len(chunks))
        logger.info("인덱싱 완료: %s → %d 청크", filename, len(chunks))

        # 이 문서를 가진 워크스페이스 컬렉션에 다시 복사
        if vdb is None:
            try:
                from app.core.workspace import get_workspace_store

                get_workspace_store().on_document_indexed(document_id)
            except Exception as e:
                logger.error("워크스페이스 동기화 실패 (%s): %s", document_id, e)

        # 5. 지식 그래프 자동 추출 (백그라운드)
        try:
            from app.core.kg_extractor import KGExtractor
            from app.core.kg_store import store_extraction_result
            from app.core.vectordb import QdrantVectorDB

            if isinstance(_vdb, QdrantVectorDB):
                logger.info("  [5/5] 지식 그래프 엔티티 추출 시작: %s", filename)
                extractor = KGExtractor()
                chunk_dicts = [
                    {"id": f"{document_id}-{c.metadata.get('chunk_index', i)}",
                     "text": c.text, "metadata": c.metadata}
                    for i, c in enumerate(chunks)
                ]
                kg_result = extractor.extract_from_document(
                    chunks=chunk_dicts,
                    document_id=document_id,
                    document_name=filename,
                )
                if kg_result.entities:
                    import asyncio
                    try:
                        loop = asyncio.get_running_loop()
                    except RuntimeError:
                        loop = None
                    if loop and loop.is_running():
                        # 이미 이벤트 루프가 실행 중 — 백그라운드 태스크로 예약
                        asyncio.ensure_future(store_extraction_result(kg_result))
                    else:
                        asyncio.run(store_extraction_result(kg_result))
                    logger.info("  지식 그래프: %d 엔티티, %d 관계 추출 완료",
                                len(kg_result.entities), len(kg_result.relations))
                else:
                    logger.info("  지식 그래프: 추출된 엔티티 없음")
        except Exception as kg_exc:
            # KG 추출 실패는 인덱싱 결과에 영향 없음
            logger.warning("  지식 그래프 추출 스킵: %s", kg_exc)

        return IndexResult(
            document_id=document_id,
            filename=filename,
            status=IndexingStatus.COMPLETED,
            total_chunks=len(chunks),
        )

    except Exception as exc:
        error_msg = f"{type(exc).__name__}: {exc}"
        logger.error("인덱싱 실패: %s — %s", filename, error_msg, exc_info=True)
        _tracker.fail(document_id, error_msg)
        return IndexResult(
            document_id=document_id,
            filename=filename,
            status=IndexingStatus.FAILED,
            error=error_msg,
        )


def index_directory(
    dir_path: str,
    embedding_provider: Optional[EmbeddingProvider] = None,
    vdb: Optional[VectorDBProvider] = None,
    tracker: Optional[IndexingTracker] = None,
) -> list[IndexResult]:
    """디렉토리 내 모든 지원 파일 일괄 인덱싱.

    Args:
        dir_path: 인덱싱할 디렉토리 경로
        embedding_provider: 임베딩 제공자
        vdb: 벡터 DB 프로바이더
        tracker: 상태 추적기

    Returns:
        list[IndexResult]: 파일별 인덱싱 결과 목록
    """
    directory = Path(dir_path)

    if not directory.is_dir():
        raise ValueError(f"디렉토리가 아닙니다: {dir_path}")

    # 지원 파일 수집
    files = sorted(
        f for f in directory.rglob("*")
        if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS
    )

    if not files:
        logger.info("지원 파일 없음: %s", dir_path)
        return []

    logger.info("디렉토리 인덱싱 시작: %s — %d개 파일", dir_path, len(files))

    results: list[IndexResult] = []
    for file_path in files:
        logger.info("  [%d/%d] %s", len(results) + 1, len(files), file_path.name)
        result = index_document(
            str(file_path),
            embedding_provider=embedding_provider,
            vdb=vdb,
            tracker=tracker,
        )
        results.append(result)

    # 요약 로깅
    success = sum(1 for r in results if r.status == IndexingStatus.COMPLETED)
    failed = sum(1 for r in results if r.status == IndexingStatus.FAILED)
    total_chunks = sum(r.total_chunks for r in results if r.status == IndexingStatus.COMPLETED)
    logger.info(
        "디렉토리 인덱싱 완료: 성공 %d, 실패 %d, 총 청크 %d",
        success, failed, total_chunks,
    )

    return results


# ---------------------------------------------------------------------------
# 내부 유틸리티
# ---------------------------------------------------------------------------

def _token_to_index(token: str) -> int:
    """sparse 벡터의 토큰 키를 양의 정수 인덱스로 변환.

    Qdrant sparse vector는 정수 인덱스를 요구하므로
    토큰 문자열을 해시하여 양의 정수로 변환.

    Args:
        token: sparse 벡터 토큰 키

    Returns:
        양의 정수 인덱스
    """
    # 내장 hash()는 프로세스마다 시드가 달라 재시작하면 인덱스가 바뀐다.
    # bge-m3 sparse 키는 토큰 ID 문자열이므로 그대로 정수로 쓰고,
    # 그 밖의 문자열은 고정 해시(blake2b)를 쓴다.
    if token.isdigit():
        return int(token) % (2**31)
    digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big") % (2**31)


def _generate_document_id(filename: str) -> str:
    """파일명 기반 document_id 생성.

    같은 파일명은 같은 ID를 가져야 재업로드 시 상태를 조회 가능.
    hashlib.sha256을 사용하여 프로세스 재시작에도 동일한 ID 보장.

    Args:
        filename: 파일명

    Returns:
        'doc-' 접두사가 붙은 식별자 문자열
    """
    h = int(hashlib.sha256(filename.encode("utf-8")).hexdigest(), 16) % (10**10)
    return f"doc-{h}"


def _build_points(
    document_id: str,
    chunks: list[Chunk],
    embedding_result: EmbeddingResult,
) -> list[dict[str, Any]]:
    """청크 + 임베딩 결과 → 벡터 DB 포인트 리스트 변환.

    각 포인트:
    - id: UUID (청크별 고유)
    - vector: {dense: [...], 선택 "sparse": dict}
    - payload: 청크 메타데이터 + document_id

    Qdrant 전용 PointStruct 대신 일반 dict를 반환하여
    모든 VectorDBProvider에서 사용 가능.

    Args:
        document_id: 문서 식별자
        chunks: 청크 리스트
        embedding_result: 임베딩 결과 (dense + sparse)

    Returns:
        list[dict]: 벡터 DB 삽입용 포인트 리스트
    """
    points = []
    has_sparse = embedding_result.sparse is not None

    for idx, chunk in enumerate(chunks):
        dense_vec = embedding_result.dense[idx]

        # Vector 구성 — sparse가 없으면 dense만 포함 (API 임베딩 모드)
        if has_sparse and embedding_result.sparse:
            vector = {
                "dense": dense_vec,
                "sparse": embedding_result.sparse[idx],
            }
        else:
            vector = {"dense": dense_vec}

        # Payload 구성
        payload = {
            **chunk.metadata,
            "document_id": document_id,
            "text": chunk.text,
        }

        point = {
            "id": str(uuid.uuid4()),
            "vector": vector,
            "payload": payload,
        }
        points.append(point)

    return points