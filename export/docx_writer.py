"""
export/docx_writer.py
Document IR → .docx 변환기.
python-docx 기반. 단락·표·이미지·페이지 구분 지원.
영한 병기 모드(맞쪽 레이아웃)도 지원.
"""
from __future__ import annotations

import io
import logging
from pathlib import Path
from typing import Optional

from core.document_model import (
    Document,
    DocumentElement,
    HeadingLevel,
    ImageBlock,
    PageBreak,
    Paragraph,
    Table,
)

logger = logging.getLogger(__name__)

# 제목 레벨 → Word 스타일 이름 매핑
_HEADING_STYLE: dict[HeadingLevel, str] = {
    HeadingLevel.H1: "Heading 1",
    HeadingLevel.H2: "Heading 2",
    HeadingLevel.H3: "Heading 3",
    HeadingLevel.H4: "Heading 4",
    HeadingLevel.BODY: "Normal",
}


class DocxWriter:
    """Document IR를 .docx 파일로 저장하는 클래스."""

    def __init__(self) -> None:
        try:
            from docx import Document as WordDocument  # type: ignore
            self._WordDocument = WordDocument
        except ImportError as exc:
            raise ImportError(
                "python-docx가 설치되지 않았습니다. 'pip install python-docx' 실행."
            ) from exc

    # ------------------------------------------------------------------
    # 원문 단독 / 번역 단독
    # ------------------------------------------------------------------

    def write_original(self, doc: Document, output_path: Path) -> None:
        """원문(영어) 단독 docx 생성."""
        word_doc = self._WordDocument()
        self._apply_styles(word_doc)
        for elem in doc.elements:
            self._add_element(word_doc, elem, use_translation=False)
        word_doc.save(str(output_path))
        logger.info(f"원문 docx 저장: {output_path}")

    def write_translated(self, doc: Document, output_path: Path) -> None:
        """한국어 번역본 단독 docx 생성."""
        word_doc = self._WordDocument()
        self._apply_styles(word_doc)
        for elem in doc.elements:
            self._add_element(word_doc, elem, use_translation=True)
        word_doc.save(str(output_path))
        logger.info(f"번역 docx 저장: {output_path}")

    # ------------------------------------------------------------------
    # 영한 병기 모드 (맞쪽 페이지: 왼쪽=영어, 오른쪽=한국어)
    # ------------------------------------------------------------------

    def write_bilingual(self, doc: Document, output_path: Path) -> None:
        """
        맞쪽(facing pages) 영한 병기 docx 생성.
        원본 페이지 단위로 영어 → 한국어 순서로 배치하며,
        각 페이지 쌍 사이에 섹션 나누기를 삽입해 홀짝을 맞춘다.
        """
        from docx.oxml.ns import qn  # type: ignore
        from docx.oxml import OxmlElement  # type: ignore

        word_doc = self._WordDocument()
        self._apply_styles(word_doc)
        self._set_facing_pages(word_doc)

        # 페이지 인덱스별로 요소 그루핑
        pages: dict[int, list[DocumentElement]] = {}
        for elem in doc.elements:
            pages.setdefault(elem.page_index, []).append(elem)

        first = True
        for page_idx in sorted(pages.keys()):
            if not first:
                # 이전 페이지 뒤에 섹션 나누기(홀수 페이지에서 시작)
                self._add_odd_page_break(word_doc)
            first = False

            # 영어 원문 페이지
            for elem in pages[page_idx]:
                self._add_element(word_doc, elem, use_translation=False)

            # 섹션 나누기 → 한국어 번역 페이지 (짝수 다음)
            self._add_page_break(word_doc)

            # 한국어 번역 페이지
            for elem in pages[page_idx]:
                self._add_element(word_doc, elem, use_translation=True)

        word_doc.save(str(output_path))
        logger.info(f"영한 병기 docx 저장: {output_path}")

    # ------------------------------------------------------------------
    # 내부 헬퍼
    # ------------------------------------------------------------------

    def _apply_styles(self, word_doc) -> None:
        """기본 폰트·스타일 설정."""
        from docx.shared import Pt  # type: ignore
        style = word_doc.styles["Normal"]
        font = style.font
        font.name = "맑은 고딕"
        font.size = Pt(10)

    def _add_element(self, word_doc, elem: DocumentElement, use_translation: bool) -> None:
        if isinstance(elem, Paragraph):
            self._add_paragraph(word_doc, elem, use_translation)
        elif isinstance(elem, Table):
            self._add_table(word_doc, elem, use_translation)
        elif isinstance(elem, ImageBlock):
            self._add_image(word_doc, elem)
        elif isinstance(elem, PageBreak):
            self._add_page_break(word_doc)

    def _add_paragraph(self, word_doc, elem: Paragraph, use_translation: bool) -> None:
        from docx.shared import Pt  # type: ignore
        text = (elem.translated_text if use_translation and elem.translated_text else elem.text)
        style_name = _HEADING_STYLE.get(elem.heading_level, "Normal")
        try:
            para = word_doc.add_paragraph(text, style=style_name)
        except Exception:
            para = word_doc.add_paragraph(text)
        if elem.style.bold:
            for run in para.runs:
                run.bold = True
        if elem.style.italic:
            for run in para.runs:
                run.italic = True

    def _add_table(self, word_doc, elem: Table, use_translation: bool) -> None:
        from docx.shared import Pt  # type: ignore
        from docx.oxml.ns import qn  # type: ignore

        if elem.rows == 0 or elem.cols == 0:
            return

        tbl = word_doc.add_table(rows=elem.rows, cols=elem.cols)
        tbl.style = "Table Grid"

        for r_idx, row in enumerate(elem.cells):
            for c_idx, cell_data in enumerate(row):
                if r_idx >= len(tbl.rows) or c_idx >= len(tbl.rows[r_idx].cells):
                    continue
                cell = tbl.rows[r_idx].cells[c_idx]
                text = (
                    cell_data.translated_text
                    if use_translation and cell_data.translated_text
                    else cell_data.text
                )
                cell.text = text or ""

        if elem.caption:
            word_doc.add_paragraph(elem.caption, style="Caption")

    def _add_image(self, word_doc, elem: ImageBlock) -> None:
        from docx.shared import Inches  # type: ignore
        img = elem.image
        img_path = elem.image_path

        try:
            if img_path and img_path.exists():
                word_doc.add_picture(str(img_path), width=Inches(5.0))
            elif img is not None:
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                buf.seek(0)
                word_doc.add_picture(buf, width=Inches(5.0))
        except Exception as exc:
            logger.warning(f"이미지 삽입 실패: {exc}")
            word_doc.add_paragraph("[이미지]", style="Normal")

        if elem.caption:
            word_doc.add_paragraph(elem.caption, style="Caption")

    def _add_page_break(self, word_doc) -> None:
        from docx.oxml.ns import qn  # type: ignore
        from docx.oxml import OxmlElement  # type: ignore
        para = word_doc.add_paragraph()
        run = para.add_run()
        run.add_break()

    def _add_odd_page_break(self, word_doc) -> None:
        """홀수 페이지에서 시작하는 섹션 나누기 (맞쪽 정렬용)."""
        from docx.oxml import OxmlElement  # type: ignore
        from docx.oxml.ns import qn  # type: ignore
        para = word_doc.add_paragraph()
        pPr = OxmlElement("w:pPr")
        sectPr = OxmlElement("w:sectPr")
        pgSz = OxmlElement("w:pgSz")
        pgSz.set(qn("w:type"), "oddPage")
        sectPr.append(pgSz)
        pPr.append(sectPr)
        para._p.insert(0, pPr)

    def _set_facing_pages(self, word_doc) -> None:
        """문서 속성을 맞쪽(facing pages) 레이아웃으로 설정."""
        from docx.oxml import OxmlElement  # type: ignore
        from docx.oxml.ns import qn  # type: ignore
        settings = word_doc.settings.element
        mirror = OxmlElement("w:mirrorMargins")
        settings.append(mirror)
