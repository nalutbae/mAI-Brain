"""mAI-Brain — FastAPI 애플리케이션 진입점

CORS 미들웨어 설정, API 라우터 등록, 헬스체크 엔드포인트
"""

import asyncio
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from scalar_fastapi import get_scalar_api_reference

from app import __version__
from app.config import get_settings

# INFO 레벨 로깅 설정 (스트리밍 디버그 등)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

settings = get_settings()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """애플리케이션 수명 주기 관리"""
    from app.core.vectordb import get_vector_db

    db_name = settings.vector_db.value
    max_retries = 30
    for attempt in range(1, max_retries + 1):
        try:
            if get_vector_db().health_check():
                logger.info("벡터 DB(%s) 연결 성공 (시도 %d/%d)", db_name, attempt, max_retries)
                break
        except Exception:
            pass
        if attempt < max_retries:
            logger.info("벡터 DB(%s) 연결 대기 중... (시도 %d/%d)", db_name, attempt, max_retries)
            await asyncio.sleep(2)
    else:
        logger.warning(
            "벡터 DB(%s) 연결 실패 (%d회 시도) - 서비스는 시작하지만 검색 기능이 동작하지 않을 수 있습니다",
            db_name,
            max_retries,
        )

    # 임베딩 모델 사전 로드. 첫 실행 때는 모델 다운로드로 몇 분이 걸릴 수 있으므로
    # 기다리지 않고 백그라운드 스레드에서 진행한다 (그동안 로그인·관리 API는 바로 응답).
    logger.info("임베딩 모델 사전 로드 시작 (백그라운드)...")
    loop = asyncio.get_running_loop()

    def _preload_embedding():
        try:
            from app.core.embedding import get_embedding_provider
            provider = get_embedding_provider()
            logger.info("임베딩 모델 사전 로드 완료: %s", type(provider).__name__)
        except Exception:
            logger.exception("임베딩 모델 사전 로드 실패 - 첫 인덱싱 시 로드됩니다")

    preload_future = loop.run_in_executor(None, _preload_embedding)

    # 에이전트 도구 등록
    from app.core.agent_tools import WebSearchTool, SummarizeDocumentTool, GenerateChartTool, SaveFileTool
    from app.core.agent_tools.registry import get_tool_registry
    _registry = get_tool_registry()
    _registry.register(WebSearchTool())
    _registry.register(SummarizeDocumentTool())
    _registry.register(GenerateChartTool())
    _registry.register(SaveFileTool())
    logger.info("에이전트 도구 %d개 등록 완료", len(_registry.get_tool_names()))

    yield

    preload_future.cancel()
    logger.info("mAI-Brain 서비스 종료")


app = FastAPI(
    title=settings.app_name,
    description="mAI-Brain — 지식 기반 검색 증강 답변 플랫폼",
    version=__version__,
    debug=settings.debug,
    lifespan=lifespan,
    redirect_slashes=False,  # nginx 프록시 환경에서 307 리다이렉트 CORS 문제 방지
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── 헬스체크 ──────────────────────────────────────────────────────────────
@app.get("/health")
async def health_check():
    return {"status": "ok", "app": settings.app_name}


@app.get("/")
async def root():
    return {
        "app": settings.app_name,
        "version": __version__,
        "docs": "/docs",
        "scalar": "/scalar",
        "health": "/health",
    }


# ── Scalar API 문서 ──────────────────────────────────────────────────────

@app.get("/scalar", include_in_schema=False)
async def scalar_html():
    """Scalar API 문서 UI (Swagger UI 대신 모던한 인터페이스)."""
    return get_scalar_api_reference(
        openapi_url=app.openapi_url,
        title=f"{settings.app_name} — API 문서",
    )


# ── 라우터 등록 ───────────────────────────────────────────────────────────
# 접근 정책
# - _CHAT: 로그인 사용자, 위젯 토큰, 또는 PUBLIC_CHAT_ENABLED=true 일 때 익명
# - _LOGIN: 로그인 사용자
# - _ADMIN_WRITES: 조회는 로그인 사용자, 변경은 관리자
# 인증 없이 열린 경로: /health, /api/auth/login|register|logout,
#   GET /api/service-chat/config, POST /api/widget/{id}/token (라우터 파일에서 개별 지정)
from fastapi import Depends
from app.core.auth_jwt import get_current_user, require_chat_access, require_user_admin_for_writes

_CHAT = [Depends(require_chat_access)]
_LOGIN = [Depends(get_current_user)]
_ADMIN_WRITES = [Depends(require_user_admin_for_writes)]

from app.api import documents
app.include_router(documents.router, prefix="/api/documents", dependencies=_ADMIN_WRITES, tags=["documents"])

from app.api import (
    chat,
    chat_stream,
    chunking,
    context,
    cross_reasoning,
    evaluation,
    feedback,
    sessions,
    settings as settings_api,
    system_prompt,
    voice,
    widget,
    workspace,
)
app.include_router(chat.router, prefix="/api/chat", dependencies=_CHAT, tags=["chat"])
app.include_router(chat_stream.router, prefix="/api/chat/stream", dependencies=_CHAT, tags=["chat-stream"])
app.include_router(chunking.router, prefix="/api/chunking", dependencies=_ADMIN_WRITES, tags=["chunking"])
app.include_router(context.router, prefix="/api/context", dependencies=_LOGIN, tags=["context"])
app.include_router(cross_reasoning.router, prefix="/api/cross-reasoning", dependencies=_LOGIN, tags=["cross-reasoning"])
app.include_router(evaluation.router, prefix="/api/evaluation", dependencies=_ADMIN_WRITES, tags=["evaluation"])
app.include_router(feedback.router, prefix="/api/feedback", dependencies=_LOGIN, tags=["feedback"])
app.include_router(sessions.router, prefix="/api/sessions", dependencies=_LOGIN, tags=["sessions"])
app.include_router(settings_api.router, prefix="/api/settings", dependencies=_ADMIN_WRITES, tags=["settings"])
app.include_router(voice.router, prefix="/api/voice", dependencies=_LOGIN, tags=["voice"])
app.include_router(widget.router, prefix="/api/widget", tags=["widget"])
app.include_router(workspace.router, prefix="/api/workspaces", dependencies=_ADMIN_WRITES, tags=["workspaces"])
app.include_router(system_prompt.router, prefix="/api/prompts", dependencies=_ADMIN_WRITES, tags=["prompts"])

# ── API 키 관리 (관리자용) ──────────────────────────────────────────────────
from app.api import api_keys, auth, admin_users
app.include_router(api_keys.router, prefix="/api/api-keys", tags=["api-keys"])

# ── 인증 ──────────────────────────────────────────────────────────────────────
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])

# ── 관리자: 사용자 관리 ──────────────────────────────────────────────────────
app.include_router(admin_users.router, prefix="/api/admin/users", tags=["admin-users"])

# ── 서비스 챗봇 설정 ──────────────────────────────────────────────────────
from app.api import service_chat
app.include_router(service_chat.router, prefix="/api/service-chat", tags=["service-chat"])

# ── 외부용 OpenAPI v1 (X-API-Key 인증 필요) ────────────────────────────────
from app.api import v1
app.include_router(v1.router, prefix="/api/v1", tags=["v1"])

# ── 에이전트 내보내기 파일 다운로드 ─────────────────────────────────────────
from app.api import agent_files
app.include_router(agent_files.router, prefix="/api/agent", dependencies=_LOGIN, tags=["agent"])

# ── 지식 그래프 ──────────────────────────────────────────────────────────────
from app.api import knowledge_graph
app.include_router(knowledge_graph.router, prefix="/api", dependencies=_ADMIN_WRITES, tags=["knowledge-graph"])