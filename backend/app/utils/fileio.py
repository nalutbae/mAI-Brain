"""파일 저장 유틸리티 — 원자적 쓰기

JSON 설정 파일을 제자리에서 덮어쓰면, 쓰는 도중 프로세스가 죽거나 두 요청이 동시에 쓸 때
파일이 깨질 수 있다. 같은 디렉토리에 임시 파일로 쓴 뒤 os.replace로 바꿔치기하고,
같은 경로에 대한 쓰기는 잠금으로 직렬화한다.
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any

_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def path_lock(path: str | os.PathLike) -> threading.Lock:
    """경로별 잠금 (읽기-수정-쓰기를 묶을 때도 사용)."""
    key = str(Path(path).resolve())
    with _locks_guard:
        lock = _locks.get(key)
        if lock is None:
            lock = _locks[key] = threading.Lock()
        return lock


def atomic_write_text(path: str | os.PathLike, text: str, encoding: str = "utf-8") -> None:
    """임시 파일에 쓴 뒤 원자적으로 교체한다."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding=encoding) as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def atomic_write_json(path: str | os.PathLike, data: Any) -> None:
    """JSON으로 직렬화해 원자적으로 저장한다."""
    atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2, default=str))
