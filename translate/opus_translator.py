"""
translate/opus_translator.py
Helsinki-NLP/opus-mt-tc-big-en-ko 모델을 사용한 로컬 NMT 번역기.
완전 오프라인(초기 다운로드 후), CPU 동작.
"""
from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Optional

from translate.base_translator import BaseTranslator

logger = logging.getLogger(__name__)

MODEL_NAME = "Helsinki-NLP/opus-mt-tc-big-en-ko"
MAX_TOKENS = 200
CHUNK_SENTENCES = 3
TRANSLATE_TIMEOUT = 60


class OpusMtTranslator(BaseTranslator):
    """Helsinki-NLP opus-mt-tc-big-en-ko 기반 로컬 번역기."""

    def __init__(self, num_beams: int = 4) -> None:
        self._num_beams = num_beams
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
        try:
            from transformers import MarianMTModel, MarianTokenizer  # type: ignore
        except ImportError as exc:
            raise ImportError(
                "transformers 패키지가 필요합니다. 'pip install transformers torch sentencepiece' 실행."
            ) from exc

        logger.info(f"번역 모델 로딩: {MODEL_NAME}")
        self._tokenizer = MarianTokenizer.from_pretrained(MODEL_NAME)
        self._model = MarianMTModel.from_pretrained(MODEL_NAME)
        logger.info("번역 모델 로딩 완료.")

    def unload_model(self) -> None:
        self._model = None
        self._tokenizer = None
        import gc; gc.collect()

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
            max_length=512,
        )
        with torch.no_grad():
            translated_tokens = self._model.generate(
                **inputs,
                max_length=512,
                num_beams=self._num_beams,
            )
        result = self._tokenizer.batch_decode(translated_tokens, skip_special_tokens=True)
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
            sent_len = len(sent.split())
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
