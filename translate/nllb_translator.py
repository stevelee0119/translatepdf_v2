"""
translate/nllb_translator.py
facebook/nllb-200-distilled-600M 기반 고품질 로컬 번역기.
모델 크기 ~1.2GB. 첫 실행 시 자동 다운로드.
"""
from __future__ import annotations

import gc
import logging
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

from translate.base_translator import BaseTranslator

logger = logging.getLogger(__name__)

MODEL_NAME = "facebook/nllb-200-distilled-600M"
SRC_LANG = "eng_Latn"
TGT_LANG = "kor_Hang"
TRANSLATE_TIMEOUT = 60
MAX_OUTPUT_LENGTH = 256


class NLLBTranslator(BaseTranslator):
    """NLLB-200 기반 고품질 번역기 (느리지만 전문 용어 처리 우수)."""

    def __init__(self, num_beams: int = 4) -> None:
        self._num_beams = min(num_beams, 2)
        self._tokenizer = None
        self._model = None

    @property
    def name(self) -> str:
        return "NLLB-200 (정확 모드)"

    @property
    def model_size_mb(self) -> int:
        return 1200

    def load_model(self) -> None:
        if self._model is not None:
            return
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
        if not text.strip():
            return text
        self.load_model()

        try:
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(self._translate_impl, text)
                return future.result(timeout=TRANSLATE_TIMEOUT)
        except FuturesTimeoutError:
            logger.warning(f"NLLB 번역 타임아웃 ({TRANSLATE_TIMEOUT}s): len={len(text)}")
            return text
        except Exception as exc:
            logger.warning(f"NLLB 번역 오류: {exc}")
            return text

    def _translate_impl(self, text: str) -> str:
        import torch  # type: ignore
        inputs = self._tokenizer(
            text,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=MAX_OUTPUT_LENGTH,
        )
        with torch.no_grad():
            translated_tokens = self._model.generate(
                **inputs,
                forced_bos_token_id=self._tokenizer.convert_tokens_to_ids(TGT_LANG),
                max_length=MAX_OUTPUT_LENGTH,
                num_beams=self._num_beams,
            )
        result = self._tokenizer.batch_decode(translated_tokens, skip_special_tokens=True)
        del inputs, translated_tokens
        return result[0] if result else text
