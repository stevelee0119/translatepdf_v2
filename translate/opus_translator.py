"""
translate/opus_translator.py
Helsinki-NLP/opus-mt-tc-big-en-ko 모델을 사용한 로컬 NMT 번역기.
완전 오프라인(초기 다운로드 후), CPU 동작.
"""
from __future__ import annotations

import gc
import logging
import re
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Optional

from translate.base_translator import BaseTranslator

logger = logging.getLogger(__name__)

MODEL_NAME = "Helsinki-NLP/opus-mt-tc-big-en-ko"
MAX_TOKENS = 150
TRANSLATE_TIMEOUT = 30
MAX_OUTPUT_LENGTH = 256


def _check_memory_mb() -> int:
    """사용 가능한 시스템 메모리(MB) 반환. 확인 불가 시 -1."""
    try:
        import psutil  # type: ignore
        return int(psutil.virtual_memory().available / 1024 / 1024)
    except ImportError:
        pass
    try:
        import os
        if hasattr(os, "sysconf"):
            pages = os.sysconf("SC_AVPHYS_PAGES")
            page_size = os.sysconf("SC_PAGE_SIZE")
            return int(pages * page_size / 1024 / 1024)
    except (ValueError, OSError):
        pass
    return -1


class OpusMtTranslator(BaseTranslator):
    """Helsinki-NLP opus-mt-tc-big-en-ko 기반 로컬 번역기."""

    def __init__(self, num_beams: int = 2) -> None:
        self._num_beams = min(num_beams, 2)
        self._tokenizer = None
        self._model = None

    @property
    def name(self) -> str:
        return "Helsinki-NLP opus-mt-tc-big-en-ko (빠른 모드)"

    @property
    def model_size_mb(self) -> int:
        return 380

    def load_model(self) -> None:
        if self._model is not None:
            return

        avail = _check_memory_mb()
        if 0 < avail < 800:
            logger.warning(f"가용 메모리 부족: {avail}MB (최소 800MB 권장)")
            gc.collect()

        try:
            from transformers import MarianMTModel, MarianTokenizer  # type: ignore
        except ImportError as exc:
            raise ImportError(
                "transformers 패키지가 필요합니다. 'pip install transformers torch sentencepiece' 실행."
            ) from exc

        logger.info(f"번역 모델 로딩: {MODEL_NAME}")
        self._tokenizer = MarianTokenizer.from_pretrained(MODEL_NAME)
        self._model = MarianMTModel.from_pretrained(MODEL_NAME)
        self._model.eval()
        logger.info("번역 모델 로딩 완료.")

    def unload_model(self) -> None:
        self._model = None
        self._tokenizer = None
        gc.collect()
        try:
            import torch  # type: ignore
            if hasattr(torch, "cuda"):
                torch.cuda.empty_cache()
        except Exception:
            pass

    def translate(self, text: str) -> str:
        if not text.strip():
            return text
        self.load_model()

        chunks = self._split_into_chunks(text)
        translated_chunks = []
        for chunk in chunks:
            if not chunk.strip():
                translated_chunks.append(chunk)
                continue
            try:
                with ThreadPoolExecutor(max_workers=1) as executor:
                    future = executor.submit(self._translate_chunk, chunk)
                    result = future.result(timeout=TRANSLATE_TIMEOUT)
                translated_chunks.append(result)
            except FuturesTimeoutError:
                logger.warning(f"번역 타임아웃 ({TRANSLATE_TIMEOUT}s): chunk len={len(chunk)}")
                translated_chunks.append(chunk)
            except Exception as exc:
                logger.warning(f"번역 실패 (chunk): {exc}")
                translated_chunks.append(chunk)

        return " ".join(translated_chunks)

    def _translate_chunk(self, chunk: str) -> str:
        import torch  # type: ignore
        inputs = self._tokenizer(
            chunk,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=MAX_OUTPUT_LENGTH,
        )
        with torch.no_grad():
            translated_tokens = self._model.generate(
                **inputs,
                max_length=MAX_OUTPUT_LENGTH,
                num_beams=self._num_beams,
            )
        result = self._tokenizer.batch_decode(translated_tokens, skip_special_tokens=True)
        del inputs, translated_tokens
        return result[0] if result else chunk

    def translate_batch(self, texts: list[str]) -> list[str]:
        self.load_model()
        results = []
        for text in texts:
            results.append(self.translate(text))
        return results

    def _split_into_chunks(self, text: str) -> list[str]:
        """
        긴 텍스트를 MAX_TOKENS 이하의 청크로 분리한다.
        문장 단위 분할 우선, 문장이 너무 길면 단어 단위로 자른다.
        """
        sentences = re.split(r'(?<=[.!?])\s+', text.strip())
        chunks = []
        current = []
        current_len = 0

        for sent in sentences:
            words = sent.split()
            sent_len = len(words)
            if sent_len > MAX_TOKENS:
                if current:
                    chunks.append(" ".join(current))
                    current = []
                    current_len = 0
                for i in range(0, sent_len, MAX_TOKENS):
                    chunks.append(" ".join(words[i:i + MAX_TOKENS]))
                continue
            if current_len + sent_len > MAX_TOKENS:
                if current:
                    chunks.append(" ".join(current))
                current = [sent]
                current_len = sent_len
            else:
                current.append(sent)
                current_len += sent_len

        if current:
            chunks.append(" ".join(current))

        return chunks or [text]
