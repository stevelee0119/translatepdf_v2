"""
translate/base_translator.py
번역 엔진 추상 기반 클래스.
"""
from __future__ import annotations

from abc import ABC, abstractmethod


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
