"""
utils/memory.py
컨테이너(cgroup) 메모리 한도 확인 — 모델 로딩 중 강제 종료(OOM)를 사전에 막는다.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

CGROUP_LIMIT_FILES = (
    Path("/sys/fs/cgroup/memory.max"),                    # cgroup v2
    Path("/sys/fs/cgroup/memory/memory.limit_in_bytes"),  # cgroup v1
)
_UNLIMITED_MB = 1024 * 1024 * 1024  # v1은 무제한을 매우 큰 수로 표시한다


def memory_limit_mb() -> Optional[int]:
    """컨테이너 메모리 한도(MB). 한도가 없거나 확인할 수 없으면 None."""
    for path in CGROUP_LIMIT_FILES:
        try:
            limit_mb = int(path.read_text().strip()) // (1024 * 1024)
        except (OSError, ValueError):
            continue
        return limit_mb if limit_mb < _UNLIMITED_MB else None
    return None


def require_memory(required_mb: int, message: str) -> None:
    """한도가 required_mb보다 작으면 RuntimeError를 발생시킨다."""
    limit = memory_limit_mb()
    if limit is not None and limit < required_mb:
        raise RuntimeError(f"메모리 부족(서버 한도 {limit:,}MB): {message}")
