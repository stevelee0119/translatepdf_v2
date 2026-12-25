"""
translate/opus_translator.py
Helsinki-NLP/opus-mt-tc-big-en-ko 모델을 사용한 로컬 NMT 번역기.
CTranslate2 int8로 실행해 메모리 사용을 줄인다.
완전 오프라인(초기 다운로드 후), CPU 동작.
"""
from __future__ import annotations

import gc
import logging
import os
import re

from translate.base_translator import BaseTranslator, needs_translation
from translate.opus_model import ensure_model

logger = logging.getLogger(__name__)

EOS_TOKEN = "</s>"
MAX_TOKENS = 80
MAX_INPUT_TOKENS = 500
DEFAULT_BEAM_SIZE = 4
UNKNOWN_MARK = "⁇"
MAX_OUTPUT_LENGTH = 200
GC_EVERY_N_CHUNKS = 20


class OpusMtTranslator(BaseTranslator):
    """Helsinki-NLP opus-mt-tc-big-en-ko 기반 로컬 번역기."""

    def __init__(self, num_beams: int = DEFAULT_BEAM_SIZE) -> None:
        # 탐색 폭 1에서는 짧은 문장에서 같은 말을 반복하는 오역이 나온다.
        # 느린 서버에서는 환경변수 OPUS_BEAM_SIZE=1로 속도를 우선할 수 있다.
        self._num_beams = int(os.environ.get("OPUS_BEAM_SIZE", num_beams))
        self._source_spm = None
        self._target_spm = None
        self._model = None
        self._chunk_counter = 0

    @property
    def name(self) -> str:
        return "Helsinki-NLP opus-mt-tc-big-en-ko (빠른 모드)"

    @property
    def model_size_mb(self) -> int:
        return 210

    def load_model(self) -> None:
        if self._model is not None:
            return

        gc.collect()

        try:
            import ctranslate2  # type: ignore
            import sentencepiece  # type: ignore
        except ImportError as exc:
            raise ImportError(
                "번역 패키지가 필요합니다. 'pip install ctranslate2 sentencepiece' 실행."
            ) from exc

        model_dir = ensure_model()
        logger.info(f"번역 모델 로딩: {model_dir}")
        self._source_spm = sentencepiece.SentencePieceProcessor(str(model_dir / "source.spm"))
        self._target_spm = sentencepiece.SentencePieceProcessor(str(model_dir / "target.spm"))
        self._model = ctranslate2.Translator(
            str(model_dir), device="cpu", compute_type="int8", inter_threads=1
        )
        logger.info("번역 모델 로딩 완료.")

    def unload_model(self) -> None:
        self._model = None
        self._source_spm = None
        self._target_spm = None
        gc.collect()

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
                logger.warning(f"번역 실패 (chunk): {exc}")
                translated_chunks.append(chunk)

            self._chunk_counter += 1
            if self._chunk_counter % GC_EVERY_N_CHUNKS == 0:
                gc.collect()

        return " ".join(translated_chunks)

    def _translate_chunk(self, chunk: str) -> str:
        # 이 모델은 영어·한국어 어휘가 분리되어 있고 배포된 vocab에는 한국어만 있다.
        # 영어 조각은 같은 번호의 한국어 조각 이름으로 바꿔 넘겨야 올바르게 번역된다.
        ids = self._source_spm.encode(chunk)[:MAX_INPUT_TOKENS]
        pieces = self._source_spm.encode(chunk, out_type=str)
        unk_id = self._source_spm.unk_id()
        unknown = [piece.replace("▁", "") for piece, i in zip(pieces, ids) if i == unk_id]
        tokens = [self._target_spm.id_to_piece(i) for i in ids] + [EOS_TOKEN]
        results = self._model.translate_batch(
            [tokens],
            beam_size=self._num_beams,
            max_decoding_length=MAX_OUTPUT_LENGTH,
        )
        output = self._target_spm.decode(results[0].hypotheses[0]) or chunk
        # 모델이 모르는 글자는 '⁇'로 나온다. 개수가 맞으면 원래 글자로 되돌린다.
        if unknown and output.count(UNKNOWN_MARK) == len(unknown):
            for original in unknown:
                output = output.replace(UNKNOWN_MARK, original, 1)
        return output

    def translate_batch(self, texts: list[str]) -> list[str]:
        self.load_model()
        return [self.translate(t) for t in texts]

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
