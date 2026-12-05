"""mAI-Brain AI 챗봇 — 세션 대화 기록 저장소

SQLite 기반 세션별 대화 기록 관리.
- 세션 생성/조회/목록
- 메시지 추가/조회
- 이전 대화 컨텍스트를 LLM 프롬프트에 포함 가능

저장 위치: backend/data/sessions.db (환경변수 SESSIONS_DB_PATH로 오버라이드 가능)
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import sqlite3

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# DB 경로
# --------------------------------------------------------------------------- #

def _get_db_path() -> Path:
    """sessions.db 파일 경로 반환.

    기본: 프로젝트 루트/data/sessions.db
    환경변수 SESSIONS_DB_PATH로 오버라이드 가능.
    """
    env_path = os.environ.get("SESSIONS_DB_PATH")
    if env_path:
        return Path(env_path)

    project_root = Path(__file__).resolve().parent.parent.parent.parent
    db_dir = project_root / "data"
    db_dir.mkdir(parents=True, exist_ok=True)
    return db_dir / "sessions.db"


# --------------------------------------------------------------------------- #
# 스키마
# --------------------------------------------------------------------------- #

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id  TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    user_id     TEXT                     -- 만든 사용자 (익명·0.2.0 이전 세션은 NULL)
);

CREATE TABLE IF NOT EXISTS messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  TEXT NOT NULL,
    role        TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
    content     TEXT NOT NULL,
    mode        TEXT,                    -- 채팅 모드 (fact/summary/column), nullable
    sources     TEXT,                    -- JSON: 검색 출처 (assistant만), nullable
    created_at  TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS pinned_documents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  TEXT NOT NULL,
    document_id TEXT NOT NULL,
    pinned_at   TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE,
    UNIQUE(session_id, document_id)
);

CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, created_at);
CREATE INDEX IF NOT EXISTS idx_sessions_updated ON sessions(updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_pinned_documents_session ON pinned_documents(session_id);
"""


# --------------------------------------------------------------------------- #
# 세션 저장소
# --------------------------------------------------------------------------- #

class SessionStore:
    """SQLite 기반 세션/메시지 저장소.

    스레드 안전: 각 메서드 호출 시 새 커넥션을 열고 닫음.
    (FastAPI는 비동기이지만 DB 작업은 동기 실행 컨텍스트에서 처리)
    """

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self._db_path = db_path or _get_db_path()
        self._init_db()

    def _init_db(self) -> None:
        """DB 스키마 초기화 (최초 1회)."""
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(self._db_path)) as conn:
            conn.executescript(_SCHEMA)
            # 0.2.0 이전 DB 마이그레이션: 세션 소유자 컬럼
            columns = {row[1] for row in conn.execute("PRAGMA table_info(sessions)")}
            if "user_id" not in columns:
                conn.execute("ALTER TABLE sessions ADD COLUMN user_id TEXT")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id, updated_at DESC)")
        logger.info("sessions.db 초기화 완료: %s", self._db_path)

    def _get_conn(self) -> sqlite3.Connection:
        """SQLite 커넥션 반환 (row factory 설정)."""
        conn = sqlite3.connect(str(self._db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")  # 동시 읽기 허용
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    # --------------------------------------------------------------- #
    # 세션 CRUD
    # --------------------------------------------------------------- #

    def create_session(self, title: Optional[str] = None, user_id: Optional[str] = None) -> dict:
        """새 세션 생성.

        Args:
            title: 세션 제목 (미지정 시 "새 대화" + 타임스탬프)
            user_id: 만든 사용자 ID (익명이면 None)

        Returns:
            세션 정보 딕셔너리
        """
        session_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        if not title:
            title = f"새 대화 ({datetime.now().strftime('%m/%d %H:%M')})"

        with self._get_conn() as conn:
            conn.execute(
                "INSERT INTO sessions (session_id, title, created_at, updated_at, user_id) VALUES (?, ?, ?, ?, ?)",
                (session_id, title, now, now, user_id),
            )

        logger.info("세션 생성: id=%s, title=%s", session_id[:8], title)
        return {
            "session_id": session_id,
            "title": title,
            "created_at": now,
            "updated_at": now,
            "user_id": user_id,
        }

    def get_session(self, session_id: str) -> Optional[dict]:
        """세션 정보 조회.

        Returns:
            세션 정보 딕셔너리, 없으면 None
        """
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()

        if row is None:
            return None

        return dict(row)

    def list_sessions(
        self, limit: int = 50, offset: int = 0, user_id: Optional[str] = None, all_users: bool = False
    ) -> list[dict]:
        """세션 목록 조회 (최근 업데이트순).

        Args:
            user_id: 이 사용자의 세션만 (all_users=False일 때)
            all_users: True면 모든 세션 (관리자용)
        """
        with self._get_conn() as conn:
            if all_users:
                rows = conn.execute(
                    "SELECT * FROM sessions ORDER BY updated_at DESC LIMIT ? OFFSET ?",
                    (limit, offset),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM sessions WHERE user_id = ? ORDER BY updated_at DESC LIMIT ? OFFSET ?",
                    (user_id, limit, offset),
                ).fetchall()

        return [dict(r) for r in rows]

    def count_sessions(self, user_id: Optional[str] = None, all_users: bool = False) -> int:
        """list_sessions와 같은 조건의 전체 세션 수."""
        with self._get_conn() as conn:
            if all_users:
                row = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()
            else:
                row = conn.execute("SELECT COUNT(*) FROM sessions WHERE user_id = ?", (user_id,)).fetchone()
        return int(row[0])

    def delete_session(self, session_id: str) -> bool:
        """세션 및 메시지 삭제.

        Returns:
            삭제 성공 여부
        """
        with self._get_conn() as conn:
            cursor = conn.execute(
                "DELETE FROM sessions WHERE session_id = ?",
                (session_id,),
            )
            return cursor.rowcount > 0

    # --------------------------------------------------------------- #
    # 메시지 CRUD
    # --------------------------------------------------------------- #

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        mode: Optional[str] = None,
        sources: Optional[list[dict]] = None,
    ) -> dict:
        """메시지 추가.

        Args:
            session_id: 세션 ID
            role: "user" | "assistant" | "system"
            content: 메시지 내용
            mode: 채팅 모드 (fact/summary/column)
            sources: 검색 출처 (assistant 메시지에만)

        Returns:
            추가된 메시지 정보
        """
        now = datetime.now(timezone.utc).isoformat()
        sources_json = json.dumps(sources, ensure_ascii=False) if sources else None

        with self._get_conn() as conn:
            conn.execute(
                """INSERT INTO messages (session_id, role, content, mode, sources, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (session_id, role, content, mode, sources_json, now),
            )
            # 세션 updated_at 갱신
            conn.execute(
                "UPDATE sessions SET updated_at = ? WHERE session_id = ?",
                (now, session_id),
            )

        return {
            "role": role,
            "content": content,
            "mode": mode,
            "sources": sources,
            "created_at": now,
        }

    def get_messages(
        self,
        session_id: str,
        limit: int = 100,
    ) -> list[dict]:
        """세션의 메시지 목록 조회 (시간순).

        Returns:
            메시지 딕셔너리 리스트
        """
        with self._get_conn() as conn:
            rows = conn.execute(
                """SELECT role, content, mode, sources, created_at
                   FROM messages
                   WHERE session_id = ?
                   ORDER BY created_at ASC
                   LIMIT ?""",
                (session_id, limit),
            ).fetchall()

        messages = []
        for r in rows:
            msg = {
                "role": r["role"],
                "content": r["content"],
                "mode": r["mode"],
                "created_at": r["created_at"],
            }
            # sources JSON 파싱
            if r["sources"]:
                try:
                    msg["sources"] = json.loads(r["sources"])
                except json.JSONDecodeError:
                    msg["sources"] = None
            messages.append(msg)

        return messages

    def get_chat_history(
        self,
        session_id: str,
        limit: int = 20,
    ) -> list[dict[str, str]]:
        """LLM 프롬프트용 대화 기록 반환.

        OpenAI Chat API 메시지 형식: [{"role": "...", "content": "..."}]

        최근 N개의 user/assistant 메시지만 반환.
        system 메시지는 LLM이 별도로 세팅하므로 제외.
        """
        with self._get_conn() as conn:
            rows = conn.execute(
                """SELECT role, content
                   FROM messages
                   WHERE session_id = ? AND role IN ('user', 'assistant')
                   ORDER BY created_at DESC
                   LIMIT ?""",
                (session_id, limit),
            ).fetchall()

        # 시간순으로 재배열 (DESC → ASC)
        rows = list(reversed(rows))

        return [{"role": r["role"], "content": r["content"]} for r in rows]

    def get_message_count(self, session_id: str) -> int:
        """세션의 메시지 수 반환."""
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) as cnt FROM messages WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        return row["cnt"] if row else 0

    # --------------------------------------------------------------- #
    # 요약 메시지 관리
    # --------------------------------------------------------------- #

    def delete_summary_messages(self, session_id: str) -> int:
        """세션의 기존 요약 메시지 삭제.

        새 요약 생성 시 기존 요약을 대체하기 위해 사용.

        Args:
            session_id: 세션 ID

        Returns:
            삭제된 메시지 수
        """
        with self._get_conn() as conn:
            cursor = conn.execute(
                """DELETE FROM messages
                   WHERE session_id = ? AND role = 'system' AND mode = 'summary'""",
                (session_id,),
            )
            deleted = cursor.rowcount
        logger.info("세션 %s 요약 메시지 %d개 삭제", session_id[:8], deleted)
        return deleted

    # --------------------------------------------------------------- #
    # 문서 고정 (Pin) 관리
    # --------------------------------------------------------------- #

    def pin_document(self, session_id: str, document_id: str) -> dict:
        """문서를 세션에 고정.

        이미 고정된 문서는 무시됩니다 (UNIQUE 제약조건).

        Args:
            session_id: 세션 ID
            document_id: 문서 ID

        Returns:
            고정 정보 딕셔너리
        """
        now = datetime.now(timezone.utc).isoformat()

        # 문서 제목(filename) 조회 시도
        title = None
        try:
            from app.core.vectordb import get_vector_db
            vdb = get_vector_db()
            docs = vdb.list_documents()
            for doc in docs:
                if str(doc.get("document_id", "")) == document_id or doc.get("filename", "") == document_id:
                    title = doc.get("filename", document_id)
                    break
        except Exception:
            pass

        with self._get_conn() as conn:
            try:
                conn.execute(
                    """INSERT INTO pinned_documents (session_id, document_id, pinned_at)
                       VALUES (?, ?, ?)""",
                    (session_id, document_id, now),
                )
                logger.info("문서 고정: session=%s, doc=%s", session_id[:8], document_id[:8])
            except Exception:
                # 이미 고정된 문서 — 무시
                logger.debug("이미 고정된 문서: session=%s, doc=%s", session_id[:8], document_id[:8])

        return {
            "session_id": session_id,
            "document_id": document_id,
            "pinned_at": now,
            "title": title,
        }

    def unpin_document(self, session_id: str, document_id: str) -> bool:
        """문서 고정 해제.

        Args:
            session_id: 세션 ID
            document_id: 문서 ID

        Returns:
            해제 성공 여부
        """
        with self._get_conn() as conn:
            cursor = conn.execute(
                """DELETE FROM pinned_documents
                   WHERE session_id = ? AND document_id = ?""",
                (session_id, document_id),
            )
            success = cursor.rowcount > 0
        if success:
            logger.info("문서 고정 해제: session=%s, doc=%s", session_id[:8], document_id[:8])
        return success

    def get_pinned_documents(self, session_id: str) -> list[dict]:
        """세션에 고정된 문서 목록 반환.

        Args:
            session_id: 세션 ID

        Returns:
            고정된 문서 정보 리스트
        """
        with self._get_conn() as conn:
            rows = conn.execute(
                """SELECT document_id, pinned_at
                   FROM pinned_documents
                   WHERE session_id = ?
                   ORDER BY pinned_at ASC""",
                (session_id,),
            ).fetchall()

        result = []
        for row in rows:
            # 문서 제목(filename) 조회 시도
            title = row["document_id"]
            try:
                from app.core.vectordb import get_vector_db

                chunks = get_vector_db().get_document_chunks(row["document_id"], limit=1)
                if chunks:
                    title = chunks[0].get("source", title)
            except Exception:
                pass

            result.append({
                "session_id": session_id,
                "document_id": row["document_id"],
                "pinned_at": row["pinned_at"],
                "title": title,
            })

        return result


# --------------------------------------------------------------------------- #
# 싱글톤
# --------------------------------------------------------------------------- #

_session_store: Optional[SessionStore] = None


def get_session_store() -> SessionStore:
    """SessionStore 싱글톤 인스턴스 반환."""
    global _session_store
    if _session_store is None:
        _session_store = SessionStore()
    return _session_store

# --------------------------------------------------------------------------- #
# 접근 검사
# --------------------------------------------------------------------------- #

def can_access_session(session: dict, user: Optional[dict]) -> bool:
    """세션을 볼 수 있는지.

    - 관리자: 모든 세션
    - 로그인 사용자: 자기 세션
    - 소유자 없는 세션(익명 채팅, 0.2.0 이전 세션): 관리자만 (채팅 이어가기는 별도 규칙)
    """
    if user is not None and user.get("role") == "admin":
        return True
    owner = session.get("user_id")
    return owner is not None and user is not None and owner == user.get("id")


def can_continue_session(session: dict, user: Optional[dict]) -> bool:
    """채팅으로 세션을 이어갈 수 있는지.

    익명 세션은 세션 ID를 아는 쪽(위젯·SDK 방문자)이 이어갈 수 있고,
    사용자 세션은 그 사용자와 관리자만 이어갈 수 있다.
    """
    if session.get("user_id") is None:
        return True
    return can_access_session(session, user)
