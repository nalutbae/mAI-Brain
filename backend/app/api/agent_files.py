"""mAI-Brain — 에이전트가 저장한 파일 다운로드

save_file 도구가 돌려주는 /api/agent/files/{filename} 링크를 처리한다.
"""

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.core.agent_tools import tools as agent_tools

router = APIRouter()


@router.get("/files/{filename}")
async def download_agent_file(filename: str):
    """에이전트 내보내기 디렉토리 안의 파일만 내려준다."""
    base = Path(agent_tools.SAVE_DIR).resolve()
    target = (base / filename).resolve()
    if target.parent != base or not target.is_file():
        raise HTTPException(status_code=404, detail="파일을 찾을 수 없습니다.")
    return FileResponse(target, filename=target.name)
