"""
export/pdf_writer.py
Document IR → .pdf 변환기.
reportlab 기반. 단락·표·이미지·페이지 구분 지원.
"""
from __future__ import annotations

import io
import logging
import os
from pathlib import Path
from xml.sax.saxutils import escape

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

_WINDOWS_FONTS = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"

# 한글 글꼴 후보: (본문, 굵게). 먼저 찾은 것을 PDF에 내장한다.
FONT_CANDIDATES: list[tuple[Path, Path]] = [
    (_WINDOWS_FONTS / "malgun.ttf", _WINDOWS_FONTS / "malgunbd.ttf"),
    (Path("/usr/share/fonts/truetype/nanum/NanumGothic.ttf"),
     Path("/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf")),
    (Path("/Library/Fonts/NanumGothic.ttf"), Path("/Library/Fonts/NanumGothicBold.ttf")),
]
# 글꼴 파일이 없을 때 쓰는 PDF 표준 한글 글꼴 (내장되지 않아 보는 프로그램의 글꼴로 표시됨)
FALLBACK_FONT = "HYGothic-Medium"
FALLBACK_WARNING = (
    "PDF: 한글 글꼴 파일을 찾지 못해 글꼴을 내장하지 못했습니다. "
    "보는 프로그램에 따라 글자 모양이 다르거나 표시되지 않을 수 있습니다."
)

_HEADING_SIZE: dict[HeadingLevel, float] = {
    HeadingLevel.H1: 18.0,
    HeadingLevel.H2: 15.0,
    HeadingLevel.H3: 13.0,
    HeadingLevel.H4: 11.5,
    HeadingLevel.BODY: 10.5,
}


class PdfWriter:
    """Document IR를 .pdf 파일로 저장하는 클래스. 각 write_* 는 경고 목록을 반환한다."""

    def __init__(self) -> None:
        try:
            import reportlab  # type: ignore  # noqa: F401
        except ImportError as exc:
            raise ImportError(
                "reportlab이 설치되지 않았습니다. 'pip install reportlab' 실행."
            ) from exc
        self._font = ""
        self._bold_font = ""

    def write_original(self, doc: Document, output_path: Path) -> list[str]:
        """원문(영어) 단독 PDF 생성."""
        return self._write(doc.elements, [False], output_path)

    def write_translated(self, doc: Document, output_path: Path) -> list[str]:
        """한국어 번역본 단독 PDF 생성."""
        return self._write(doc.elements, [True], output_path)

    def write_bilingual(self, doc: Document, output_path: Path) -> list[str]:
        """영한 병기 PDF 생성 — 원본 쪽마다 영어 쪽 다음에 한국어 쪽을 둔다."""
        return self._write(doc.elements, [False, True], output_path)

    # ------------------------------------------------------------------
    # 내부 헬퍼
    # ------------------------------------------------------------------

    def _write(self, elements: list[DocumentElement], versions: list[bool], output_path: Path) -> list[str]:
        from reportlab.lib.pagesizes import A4  # type: ignore
        from reportlab.lib.units import mm  # type: ignore
        from reportlab.platypus import PageBreak as PdfPageBreak  # type: ignore
        from reportlab.platypus import SimpleDocTemplate  # type: ignore

        warnings = self._register_fonts()
        pdf = SimpleDocTemplate(
            str(output_path), pagesize=A4,
            leftMargin=20 * mm, rightMargin=20 * mm, topMargin=20 * mm, bottomMargin=20 * mm,
        )

        pages: dict[int, list[DocumentElement]] = {}
        for elem in elements:
            pages.setdefault(elem.page_index, []).append(elem)

        story: list = []
        for page_index in sorted(pages):
            for use_translation in versions:
                if story:
                    story.append(PdfPageBreak())
                for elem in pages[page_index]:
                    story.extend(self._flowables(elem, use_translation, pdf.width, pdf.height))

        pdf.build(story)
        logger.info(f"pdf 저장: {output_path}")
        return warnings

    def _register_fonts(self) -> list[str]:
        """한글 글꼴을 등록한다. 글꼴 파일이 없으면 표준 글꼴로 대신하고 경고를 반환한다."""
        from reportlab.pdfbase import pdfmetrics  # type: ignore
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont  # type: ignore
        from reportlab.pdfbase.ttfonts import TTFont  # type: ignore

        for regular, bold in FONT_CANDIDATES:
            if not regular.exists():
                continue
            self._font = "Korean"
            pdfmetrics.registerFont(TTFont(self._font, str(regular)))
            self._bold_font = self._font
            if bold.exists():
                self._bold_font = "Korean-Bold"
                pdfmetrics.registerFont(TTFont(self._bold_font, str(bold)))
            return []

        pdfmetrics.registerFont(UnicodeCIDFont(FALLBACK_FONT))
        self._font = self._bold_font = FALLBACK_FONT
        return [FALLBACK_WARNING]

    def _style(self, level: HeadingLevel = HeadingLevel.BODY, bold: bool = False):
        from reportlab.lib.styles import ParagraphStyle  # type: ignore

        size = _HEADING_SIZE.get(level, _HEADING_SIZE[HeadingLevel.BODY])
        heading = level != HeadingLevel.BODY
        return ParagraphStyle(
            name=f"{level.name}-{bold}",
            fontName=self._bold_font if (heading or bold) else self._font,
            fontSize=size,
            leading=size * 1.5,
            spaceBefore=size * 0.6 if heading else 0,
            spaceAfter=size * 0.5,
            wordWrap="CJK",   # 한글은 띄어쓰기 없이도 줄바꿈되어야 한다
        )

    def _flowables(self, elem: DocumentElement, use_translation: bool, width: float, height: float) -> list:
        from reportlab.platypus import PageBreak as PdfPageBreak  # type: ignore
        from reportlab.platypus import Paragraph as PdfParagraph  # type: ignore

        if isinstance(elem, Paragraph):
            text = elem.translated_text if use_translation and elem.translated_text else elem.text
            return [PdfParagraph(_markup(text), self._style(elem.heading_level, elem.style.bold))]
        if isinstance(elem, Table):
            return self._table(elem, use_translation, width)
        if isinstance(elem, ImageBlock):
            return self._image(elem, width, height)
        if isinstance(elem, PageBreak):
            return [PdfPageBreak()]
        return []

    def _table(self, elem: Table, use_translation: bool, width: float) -> list:
        from reportlab.lib import colors  # type: ignore
        from reportlab.platypus import Paragraph as PdfParagraph  # type: ignore
        from reportlab.platypus import Spacer  # type: ignore
        from reportlab.platypus import Table as PdfTable  # type: ignore

        if elem.rows == 0 or elem.cols == 0:
            return []
        style = self._style()
        rows = []
        for row in elem.cells:
            cells = []
            for col in range(elem.cols):
                cell = row[col] if col < len(row) else None
                text = ""
                if cell is not None:
                    text = cell.translated_text if use_translation and cell.translated_text else cell.text
                cells.append(PdfParagraph(_markup(text or ""), style))
            rows.append(cells)

        table = PdfTable(rows, colWidths=[width / elem.cols] * elem.cols)
        table.setStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ])
        flowables = [table, Spacer(1, 8)]
        if elem.caption:
            flowables.append(PdfParagraph(_markup(elem.caption), style))
        return flowables

    def _image(self, elem: ImageBlock, width: float, height: float) -> list:
        from reportlab.platypus import Image as PdfImage  # type: ignore
        from reportlab.platypus import Paragraph as PdfParagraph  # type: ignore

        try:
            image = elem.image
            if image is None and elem.image_path and elem.image_path.exists():
                from PIL import Image  # type: ignore
                image = Image.open(elem.image_path)
            if image is None:
                return []
            buffer = io.BytesIO()
            image.convert("RGB").save(buffer, format="PNG")
            buffer.seek(0)
            # 쪽 안에 들어가도록 비율을 유지해 줄인다.
            scale = min(width / image.width, (height * 0.8) / image.height, 1.0)
            flowables = [PdfImage(buffer, width=image.width * scale, height=image.height * scale)]
        except Exception as exc:
            logger.warning(f"이미지 삽입 실패: {exc}")
            return [PdfParagraph("[이미지]", self._style())]

        if elem.caption:
            flowables.append(PdfParagraph(_markup(elem.caption), self._style()))
        return flowables


def _markup(text: str) -> str:
    """reportlab 단락 마크업에서 특수문자로 해석되지 않도록 바꾼다."""
    return escape(text).replace("\n", "<br/>")
