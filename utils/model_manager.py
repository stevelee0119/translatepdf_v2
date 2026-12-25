"""
utils/model_manager.py
HuggingFace 모델 다운로드·캐시 관리.
저장 위치: %APPDATA%/translatepdf_v2/models
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Callable, Optional

logger = logging.getLogger(__name__)

MODEL_CACHE_DIR = Path(os.environ.get("APPDATA", Path.home())) / "translatepdf_v2" / "models"

MODELS = {
    "opus": {
        "repo_id": "Helsinki-NLP/opus-mt-tc-big-en-ko",
        "size_mb": 210,
        "description": "빠른 번역 (opus-mt-tc-big-en-ko, ~210MB)",
    },
    "nllb": {
        "repo_id": "facebook/nllb-200-distilled-600M",
        "size_mb": 1200,
        "description": "정확한 번역 (NLLB-200, ~1.2GB)",
    },
}


class ModelManager:
    """모델 다운로드 상태 확인 및 다운로드 실행."""

    def __init__(self, cache_dir: Optional[Path] = None) -> None:
        self._cache_dir = cache_dir or MODEL_CACHE_DIR
        self._cache_dir.mkdir(parents=True, exist_ok=True)

    def is_downloaded(self, engine: str) -> bool:
        """모델이 이미 로컬에 있는지 확인 (HuggingFace 캐시 디렉터리 존재 여부)."""
        info = MODELS.get(engine)
        if not info:
            return False
        if engine == "opus":
            # opus는 변환된 CTranslate2 모델이 있어야 바로 실행할 수 있다.
            from translate.opus_model import find_model_dir, is_ready
            return is_ready(find_model_dir())
        repo_id = info["repo_id"]
        # HuggingFace는 ~/.cache/huggingface 에 저장하므로 그쪽도 체크
        hf_cache = Path.home() / ".cache" / "huggingface" / "hub"
        repo_dir_name = "models--" + repo_id.replace("/", "--")
        return (hf_cache / repo_dir_name).exists()

    def get_model_info(self, engine: str) -> dict:
        return MODELS.get(engine, {})

    def download(
        self,
        engine: str,
        progress_callback: Optional[Callable[[str, float], None]] = None,
    ) -> None:
        """
        HuggingFace Hub에서 모델을 다운로드한다.
        progress_callback(message, 0.0~1.0)
        """
        info = MODELS.get(engine)
        if not info:
            raise ValueError(f"알 수 없는 번역 엔진: {engine}")

        repo_id = info["repo_id"]
        if progress_callback:
            progress_callback(f"'{info['description']}' 다운로드 시작...", 0.0)

        try:
            from huggingface_hub import snapshot_download  # type: ignore
            snapshot_download(repo_id=repo_id, local_dir=None)
            if progress_callback:
                progress_callback("다운로드 완료.", 1.0)
        except ImportError:
            # huggingface_hub 없으면 transformers 자체 다운로드에 위임
            if progress_callback:
                progress_callback("모델 첫 실행 시 자동으로 다운로드됩니다.", 1.0)
        except Exception as exc:
            logger.error(f"모델 다운로드 실패: {exc}")
            raise

    def list_downloaded(self) -> list[str]:
        """다운로드된 엔진 목록 반환."""
        return [engine for engine in MODELS if self.is_downloaded(engine)]
