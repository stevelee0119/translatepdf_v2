"""
translate/nllb_translator.py
facebook/nllb-200-distilled-600M 기반 고품질 로컬 번역기.
모델 크기 ~1.2GB. 첫 실행 시 자동 다운로드.
"""
from __future__ import annotations

import gc
import logging
import re

from translate.base_translator import BaseTranslator, needs_translation
from utils.memory import require_memory

logger = logging.getLogger(__name__)

MODEL_NAME = "facebook/nllb-200-distilled-600M"
SRC_LANG = "eng_Latn"
TGT_LANG = "kor_Hang"
REQUIRED_MEMORY_MB = 3500  # 실측 최대 약 3.1GB
MAX_TOKENS = 80
MAX_OUTPUT_LENGTH = 200
GC_EVERY_N_CHUNKS = 20


class NLLBTranslator(BaseTranslator):
    """NLLB-200 기반 고품질 번역기 (느리지만 전문 용어 처리 우수)."""

    def __init__(self, num_beams: int = 1) -> None:
        self._num_beams = 1
        self._tokenizer = None
        self._model = None
        self._chunk_counter = 0

    @property
    def name(self) -> str:
        return "NLLB-200 (정확 모드)"

    @property
    def model_size_mb(self) -> int:
        return 1200

    def load_model(self) -> None:
        if self._model is not None:
            return

        gc.collect()
        require_memory(
            REQUIRED_MEMORY_MB,
            "정확한 번역(NLLB-200)은 약 3.5GB가 필요합니다. '빠른 번역'을 선택하세요.",
        )

        try:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer  # type: ignore
        except ImportError as exc:
            raise ImportError(
                "transformers 패키지가 필요합니다. 'pip install transformers torch sentencepiece' 실행."
            ) from exc

        logger.info(f"NLLB 모델 로딩: {MODEL_NAME}")
        self._tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
        self._model = AutoModelForSeq2SeqLM.from_pretrained(MODEL_NAME)
        self._model.eval()
        logger.info("NLLB 모델 로딩 완료.")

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
        if not needs_translation(text):
            return text
        self.load_model()

        chunks = self._split_into_chunks(text)
        translated_chunks = []
        for chunk in chunks:
            if not chunk.strip():
                translated_chunks.append(chunk)
                continue
            try:
                result = self._translate_chunk(chunk)
                translated_chunks.append(result)
            except Exception as exc:
                logger.warning(f"NLLB 번역 오류 (chunk): {exc}")
                translated_chunks.append(chunk)

            self._chunk_counter += 1
            if self._chunk_counter % GC_EVERY_N_CHUNKS == 0:
                gc.collect()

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
                forced_bos_token_id=self._tokenizer.convert_tokens_to_ids(TGT_LANG),
                max_new_tokens=MAX_OUTPUT_LENGTH,
                num_beams=self._num_beams,
            )
        result = self._tokenizer.batch_decode(translated_tokens, skip_special_tokens=True)
        del inputs, translated_tokens
        return result[0] if result else chunk

    def _split_into_chunks(self, text: str) -> list[str]:
        sentences = re.split(r'(?<=[.!?])\s+', text.strip())
        chunks: list[str] = []
        current: list[str] = []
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
