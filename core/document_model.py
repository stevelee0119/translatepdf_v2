"""
core/document_model.py
공통 중간 표현(Intermediate Representation) 데이터클래스.
모든 모듈이 이 구조를 통해 문서 요소를 주고받는다.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path
from typing import Optional

from PIL import Image


# ---------------------------------------------------------------------------
# 스타일 열거형
# ---------------------------------------------------------------------------

class HeadingLevel(Enum):
    H1 = 1
    H2 = 2
    H3 = 3
    H4 = 4
    BODY = 0   # 일반 본문


class TextAlign(Enum):
    LEFT = auto()
    CENTER = auto()
    RIGHT = auto()
    JUSTIFY = auto()


# ---------------------------------------------------------------------------
# 기본 추상 요소
# ---------------------------------------------------------------------------

@dataclass
class DocumentElement:
    """모든 문서 요소의 기반 클래스."""
    page_index: int = 0          # 원본 PDF 페이지 인덱스(0-based)
    needs_review: bool = False   # 검수 권장 플래그


# ---------------------------------------------------------------------------
# 구체 요소들
# ---------------------------------------------------------------------------

@dataclass
class TextStyle:
    bold: bool = False
    italic: bool = False
    font_size: float = 11.0
    align: TextAlign = TextAlign.LEFT


@dataclass
class Paragraph(DocumentElement):
    text: str = ""
    heading_level: HeadingLevel = HeadingLevel.BODY
    style: TextStyle = field(default_factory=TextStyle)
    translated_text: Optional[str] = None   # 번역 결과


@dataclass
class CellData:
    text: str = ""
    translated_text: Optional[str] = None
    row_span: int = 1
    col_span: int = 1


@dataclass
class Table(DocumentElement):
    rows: int = 0
    cols: int = 0
    cells: list[list[CellData]] = field(default_factory=list)
    caption: Optional[str] = None
    # cells[row][col]  — 병합 셀은 row_span/col_span으로 표현


@dataclass
class ImageBlock(DocumentElement):
    image: Optional[Image.Image] = None
    image_path: Optional[Path] = None     # 디스크에 저장된 경우
    caption: Optional[str] = None
    width_pt: float = 0.0
    height_pt: float = 0.0


@dataclass
class PageBreak(DocumentElement):
    """명시적 페이지 구분."""
    pass


@dataclass
class HorizontalRule(DocumentElement):
    """수평선(구분선)."""
    pass


# ---------------------------------------------------------------------------
# 문서 전체
# ---------------------------------------------------------------------------

@dataclass
class DocumentMeta:
    title: str = ""
    author: str = ""
    source_pdf: str = ""
    page_count: int = 0
    has_text_layer: bool = True


@dataclass
class Document:
    meta: DocumentMeta = field(default_factory=DocumentMeta)
    elements: list[DocumentElement] = field(default_factory=list)

    # 처리 로그
    failed_pages: list[int] = field(default_factory=list)
    review_tables: list[int] = field(default_factory=list)   # 검수 권장 표가 있는 페이지

    def add(self, element: DocumentElement) -> None:
        self.elements.append(element)

    def paragraphs(self) -> list[Paragraph]:
        return [e for e in self.elements if isinstance(e, Paragraph)]

    def tables(self) -> list[Table]:
        return [e for e in self.elements if isinstance(e, Table)]

    def images(self) -> list[ImageBlock]:
        return [e for e in self.elements if isinstance(e, ImageBlock)]
