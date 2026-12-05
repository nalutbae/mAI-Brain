"""mAI-Brain — JWT 인증 및 사용자 세션 관리

액세스 토큰: 쿠키(HttpOnly)에 저장, 24시간 유효
리프레시 토큰: 향후 구현 예정

FastAPI Depends()로 현재 사용자를 주입받을 수 있습니다.
"""

import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from jose import JWTError, jwt

from app.models.user import ROLE_ADMIN, get_user_store

logger = logging.getLogger(__name__)

# ── JWT 설정 ─────────────────────────────────────────────────────────────────

# 예전 버전에서 쓰던 기본값. 이 값이 설정되어 있으면 무시하고 랜덤 시크릿을 사용한다.
_INSECURE_JWT_SECRETS = {
    "",
    "mai-brain-jwt-secret-change-in-production-2024",
    "change-me-to-a-long-random-string-in-production",
}


def _load_jwt_secret() -> str:
    """JWT 서명 키를 결정한다.

    1. 환경변수 JWT_SECRET (안전하지 않은 기본값이 아닐 때)
    2. data/.jwt_secret 파일 (없으면 랜덤 생성 후 저장)
    """
    env_secret = os.environ.get("JWT_SECRET", "").strip()
    if env_secret and env_secret not in _INSECURE_JWT_SECRETS:
        return env_secret
    if env_secret:
        logger.warning("JWT_SECRET이 예시 기본값입니다. 무시하고 자동 생성한 시크릿을 사용합니다.")

    data_dir = Path(os.environ.get("MAI_DATA_DIR", Path(__file__).resolve().parent.parent.parent / "data"))
    secret_path = data_dir / ".jwt_secret"
    if secret_path.exists():
        stored = secret_path.read_text().strip()
        if stored:
            return stored
    new_secret = secrets.token_urlsafe(48)
    secret_path.parent.mkdir(parents=True, exist_ok=True)
    secret_path.write_text(new_secret)
    try:
        secret_path.chmod(0o600)
    except OSError:
        pass
    logger.info("JWT 시크릿을 생성했습니다: %s", secret_path)
    return new_secret


JWT_SECRET = _load_jwt_secret()
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 24
COOKIE_NAME = "mai_access_token"


def create_access_token(user_id: str, role: str, username: str) -> str:
    """JWT 액세스 토큰 생성."""
    expire = datetime.now(timezone.utc) + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    payload = {
        "sub": user_id,
        "role": role,
        "username": username,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    """JWT 토큰 디코딩. 유효하지 않으면 None."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except JWTError:
        return None


# ── FastAPI 의존성 ──────────────────────────────────────────────────────────

async def get_current_user(request: Request) -> dict:
    """현재 로그인한 사용자 반환. 미인증 시 401."""
    token = None

    # 1. 쿠키에서 토큰 확인
    token = request.cookies.get(COOKIE_NAME)

    # 2. Authorization 헤더에서 확인 (fallback)
    if not token:
        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="로그인이 필요합니다.",
        )

    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="유효하지 않은 토큰입니다.",
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="유효하지 않은 토큰입니다.",
        )

    store = get_user_store()
    user = store.get_user(user_id)

    if not user or not user.get("is_active"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="비활성화된 계정입니다.",
        )

    return user


async def get_current_user_optional(request: Request) -> Optional[dict]:
    """현재 사용자 반환 (로그인하지 않아도 None 반환)."""
    try:
        return await get_current_user(request)
    except HTTPException:
        return None


async def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    """관리자 권한 검증 의존성. 비관리자 시 403."""
    if current_user.get("role") != ROLE_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="관리자 권한이 필요합니다.",
        )
    return current_user


_READ_METHODS = {"GET", "HEAD", "OPTIONS"}


async def require_user_admin_for_writes(request: Request) -> dict:
    """라우터 단위 의존성: 조회는 로그인 사용자, 변경(POST/PUT/PATCH/DELETE)은 관리자만."""
    user = await get_current_user(request)
    if request.method not in _READ_METHODS and user.get("role") != ROLE_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="관리자 권한이 필요합니다.",
        )
    return user


async def require_chat_access(request: Request) -> Optional[dict]:
    """채팅 엔드포인트 접근 검사.

    허용 순서:
    1. 로그인한 사용자 (쿠키 또는 Bearer JWT)
    2. 유효한 위젯 토큰 (Authorization: Bearer <widget token>)
    3. PUBLIC_CHAT_ENABLED=true 일 때 익명 접근 (서비스 챗봇 SDK용)
    """
    user = await get_current_user_optional(request)
    if user:
        return user

    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        from app.core.widget import get_token_issuer

        if get_token_issuer().verify_token(auth_header[7:]):
            return None

    from app.config import get_settings

    if get_settings().public_chat_enabled:
        return None

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="로그인이 필요합니다.",
    )


def is_admin(user: Optional[dict]) -> bool:
    """사용자가 관리자인지 확인."""
    return user is not None and user.get("role") == ROLE_ADMIN