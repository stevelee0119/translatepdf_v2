"""
translate/opus_model.py
opus-mt-tc-big-en-ko 모델을 CTranslate2 int8 형식으로 변환·보관한다.

변환에는 torch와 약 2GB 메모리가 필요하지만, 변환된 모델(약 210MB)은
torch 없이 512MB 서버에서도 실행된다. 서버 배포 시에는 빌드 단계에서 실행한다:

    python -m translate.opus_model
"""
from __future__ import annotations

import logging
import os
import shutil
from pathlib import Path

from utils.memory import require_memory
from utils.model_manager import MODEL_CACHE_DIR

logger = logging.getLogger(__name__)

MODEL_NAME = "Helsinki-NLP/opus-mt-tc-big-en-ko"
MODEL_DIR_NAME = "opus-mt-tc-big-en-ko-ct2-int8"
BUNDLED_MODEL_DIR = Path(__file__).resolve().parent.parent / "models" / MODEL_DIR_NAME
CONVERT_MEMORY_MB = 2048


def find_model_dir() -> Path:
    """모델 위치: 환경변수 → 빌드 때 만든 폴더 → 사용자 캐시."""
    override = os.environ.get("OPUS_MODEL_DIR")
    if override:
        return Path(override)
    if is_ready(BUNDLED_MODEL_DIR):
        return BUNDLED_MODEL_DIR
    return MODEL_CACHE_DIR / MODEL_DIR_NAME


def is_ready(model_dir: Path) -> bool:
    return all((model_dir / name).exists() for name in ("model.bin", "source.spm", "target.spm"))


def ensure_model() -> Path:
    """변환된 모델 경로를 반환한다. 없으면 내려받아 변환한다."""
    model_dir = find_model_dir()
    if not is_ready(model_dir):
        require_memory(
            CONVERT_MEMORY_MB,
            "번역 모델이 준비되지 않았습니다. 배포 빌드 명령에 "
            "'python -m translate.opus_model'을 추가하세요.",
        )
        convert(model_dir)
    return model_dir


def convert(model_dir: Path) -> None:
    """공식 모델을 내려받아 int8로 변환한다."""
    from ctranslate2.converters import TransformersConverter  # type: ignore

    logger.info(f"번역 모델 변환 중: {MODEL_NAME} → {model_dir}")
    model_dir.parent.mkdir(parents=True, exist_ok=True)
    # 중간에 중단된 변환 결과가 완성본으로 오인되지 않도록 임시 폴더에서 만든다.
    temp_dir = model_dir.with_name(model_dir.name + ".tmp")
    TransformersConverter(
        MODEL_NAME, copy_files=["source.spm", "target.spm"]
    ).convert(str(temp_dir), quantization="int8_float32", force=True)
    if model_dir.exists():
        shutil.rmtree(model_dir)
    temp_dir.rename(model_dir)
    logger.info("번역 모델 변환 완료.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    if is_ready(BUNDLED_MODEL_DIR):
        logger.info(f"이미 준비됨: {BUNDLED_MODEL_DIR}")
    else:
        convert(BUNDLED_MODEL_DIR)
