"""
translate/base_translator.py
번역 엔진 추상 기반 클래스.
"""
from __future__ import annotations

import re
from abc import ABC, abstractmethod

_LATIN = re.compile(r"[A-Za-z]")
_HANGUL = re.compile(r"[가-힣]")
MIN_LATIN_LETTERS = 2
HANGUL_WEIGHT = 3   # 한글 한 글자는 대략 영문 세 글자 분량이다


def needs_translation(text: str) -> bool:
    """
    영어로 볼 수 있는 글인지 판정한다.
    이미 한국어인 글이나 숫자·기호뿐인 글을 영한 번역 모델에 넣으면
    뜻 없는 글자나 없는 내용을 만들어 내므로, 그런 글은 원문 그대로 둔다.
    """
    latin = len(_LATIN.findall(text))
    hangul = len(_HANGUL.findall(text))
    return latin >= MIN_LATIN_LETTERS and latin > hangul * HANGUL_WEIGHT


class BaseTranslator(ABC):
    """모든 번역 엔진이 구현해야 할 인터페이스."""

    @abstractmethod
    def load_model(self) -> None:
        """모델을 메모리에 로드한다 (최초 1회)."""

    @abstractmethod
    def unload_model(self) -> None:
        """메모리에서 모델을 해제한다."""

    @abstractmethod
    def translate(self, text: str) -> str:
        """영어 text를 한국어로 번역하여 반환한다."""

    def translate_batch(self, texts: list[str]) -> list[str]:
        """기본 구현: 단건 번역을 반복. 서브클래스에서 배치 최적화 가능."""
        return [self.translate(t) for t in texts]

    @property
    @abstractmethod
    def name(self) -> str:
        """번역 엔진 이름."""

    @property
    @abstractmethod
    def model_size_mb(self) -> int:
        """모델 대략적 크기(MB) — UI 다운로드 안내용."""
