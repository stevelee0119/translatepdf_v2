"""
core/pdf_handler.py
PDF 로드·페이지 렌더링·텍스트 레이어 판별을 담당한다.
- pypdfium2: 페이지 → PIL Image 렌더링 (미리보기, OCR 입력용)
- pdfplumber: 텍스트 레이어 존재 여부 판별 + 직접 텍스트 추출
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Generator, Optional

import pdfplumber
import pypdfium2 as pdfium
from PIL import Image

from core.document_model import (
    CellData,
    Document,
    DocumentMeta,
    HeadingLevel,
    ImageBlock,
    Paragraph,
    Table,
    TextStyle,
)

logger = logging.getLogger(__name__)

# 텍스트 레이어 존재 판별 임계치: 페이지당 추출 문자가 이 수 이상이면 "텍스트 레이어 있음"
TEXT_LAYER_THRESHOLD = 30


def has_text_layer(plumber_page) -> bool:
    """pdfplumber 페이지 객체로 텍스트 레이어 유무를 판별한다."""
    text = plumber_page.extract_text() or ""
    return len(text.strip()) >= TEXT_LAYER_THRESHOLD


def render_page_to_image(
    pdf_doc: pdfium.PdfDocument,
    page_index: int,
    dpi: int = 200,
) -> Image.Image:
    """pypdfium2로 페이지를 PIL Image로 렌더링한다."""
    page = pdf_doc[page_index]
    scale = dpi / 72.0
    bitmap = page.render(scale=scale, rotation=0)
    pil_image = bitmap.to_pil()
    page.close()
    return pil_image


def render_thumbnail(
    pdf_doc: pdfium.PdfDocument,
    page_index: int,
    max_width: int = 200,
) -> Image.Image:
    """GUI 미리보기용 썸네일 생성."""
    img = render_page_to_image(pdf_doc, page_index, dpi=72)
    ratio = max_width / img.width
    new_size = (max_width, int(img.height * ratio))
    return img.resize(new_size, Image.LANCZOS)


def extract_text_elements_from_page(
    plumber_page,
    page_index: int,
) -> list:
    """
    텍스트 레이어가 있는 페이지에서 pdfplumber로 직접 요소를 추출한다.
    반환: List[Paragraph | Table | ImageBlock]
    """
    elements = []

    # --- 표 추출 ---
    tables = plumber_page.extract_tables()
    table_bboxes = [t.bbox for t in plumber_page.find_tables()] if hasattr(plumber_page, 'find_tables') else []

    for raw_table in tables:
        if not raw_table:
            continue
        rows = len(raw_table)
        cols = max(len(r) for r in raw_table) if rows else 0
        cells = []
        for r_idx, row in enumerate(raw_table):
            cell_row = []
            for c_idx in range(cols):
                cell_text = ""
                if c_idx < len(row):
                    cell_text = row[c_idx] or ""
                cell_row.append(CellData(text=cell_text.strip()))
            cells.append(cell_row)
        tbl = Table(
            page_index=page_index,
            rows=rows,
            cols=cols,
            cells=cells,
        )
        elements.append(tbl)

    # --- 텍스트(단락) 추출 ---
    words = plumber_page.extract_words(keep_blank_chars=False, use_text_flow=True)
    if not words:
        raw_text = plumber_page.extract_text() or ""
        for line in raw_text.splitlines():
            line = line.strip()
            if line:
                elements.append(Paragraph(
                    page_index=page_index,
                    text=line,
                    heading_level=_guess_heading_level(line),
                    style=TextStyle(),
                ))
        return elements

    # 단어 → 라인 → 단락으로 그루핑 (y 좌표 기준)
    lines: list[list[dict]] = []
    current_line: list[dict] = []
    prev_top: Optional[float] = None
    LINE_GAP = 4.0

    for word in words:
        top = word.get("top", 0)
        if prev_top is None or abs(top - prev_top) <= LINE_GAP:
            current_line.append(word)
        else:
            if current_line:
                lines.append(current_line)
            current_line = [word]
        prev_top = top
    if current_line:
        lines.append(current_line)

    for line_words in lines:
        line_text = " ".join(w["text"] for w in line_words).strip()
        if not line_text:
            continue
        avg_size = sum(w.get("size", 11) for w in line_words) / len(line_words)
        style = TextStyle(font_size=avg_size)
        elements.append(Paragraph(
            page_index=page_index,
            text=line_text,
            heading_level=_guess_heading_level(line_text, avg_size),
            style=style,
        ))

    return elements


def _guess_heading_level(text: str, font_size: float = 11.0) -> HeadingLevel:
    """휴리스틱으로 제목 레벨을 추정한다."""
    stripped = text.strip()
    if font_size >= 20 or (stripped.isupper() and len(stripped) < 60 and font_size >= 14):
        return HeadingLevel.H1
    if font_size >= 16:
        return HeadingLevel.H2
    if font_size >= 14:
        return HeadingLevel.H3
    return HeadingLevel.BODY


class PDFHandler:
    """PDF 파일 로딩 및 페이지별 분석을 담당하는 핸들러."""

    def __init__(self, pdf_path: str | Path) -> None:
        self.pdf_path = Path(pdf_path)
        self._pdfium_doc: Optional[pdfium.PdfDocument] = None
        self._plumber_pdf = None
        self._page_count: int = 0

    def open(self) -> None:
        self._pdfium_doc = pdfium.PdfDocument(str(self.pdf_path))
        self._plumber_pdf = pdfplumber.open(str(self.pdf_path))
        self._page_count = len(self._pdfium_doc)
        logger.info(f"PDF 열기: {self.pdf_path.name}, 총 {self._page_count}페이지")

    def close(self) -> None:
        if self._plumber_pdf:
            self._plumber_pdf.close()
        if self._pdfium_doc:
            self._pdfium_doc.close()

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *args):
        self.close()

    @property
    def page_count(self) -> int:
        return self._page_count

    def page_has_text_layer(self, page_index: int) -> bool:
        """해당 페이지의 텍스트 레이어 유무 반환."""
        plumber_page = self._plumber_pdf.pages[page_index]
        return has_text_layer(plumber_page)

    def render_page(self, page_index: int, dpi: int = 200) -> Image.Image:
        return render_page_to_image(self._pdfium_doc, page_index, dpi=dpi)

    def render_thumbnail(self, page_index: int, max_width: int = 200) -> Image.Image:
        return render_thumbnail(self._pdfium_doc, page_index, max_width=max_width)

    def extract_text_elements(self, page_index: int) -> list:
        """텍스트 레이어 페이지에서 직접 요소 추출."""
        plumber_page = self._plumber_pdf.pages[page_index]
        return extract_text_elements_from_page(plumber_page, page_index)

    def get_meta(self) -> DocumentMeta:
        try:
            meta_dict = self._pdfium_doc.get_metadata_dict(skip_empty=True)
        except (AttributeError, TypeError):
            # pypdfium2 버전에 따라 API 다를 수 있음
            try:
                meta_dict = self._pdfium_doc.get_metadata_dict()
            except Exception:
                meta_dict = {}
        return DocumentMeta(
            title=meta_dict.get("Title", self.pdf_path.stem),
            author=meta_dict.get("Author", ""),
            source_pdf=str(self.pdf_path),
            page_count=self._page_count,
        )

    def iter_pages(
        self,
        start: int = 0,
        end: Optional[int] = None,
        dpi: int = 200,
    ) -> Generator[tuple[int, bool, Image.Image], None, None]:
        """
        페이지별로 (page_index, has_text, pil_image) 를 yield.
        end 는 포함(inclusive). None 이면 마지막 페이지까지.
        """
        if end is None:
            end = self._page_count - 1
        end = min(end, self._page_count - 1)

        for idx in range(start, end + 1):
            text_ok = self.page_has_text_layer(idx)
            img = self.render_page(idx, dpi=dpi)
            yield idx, text_ok, img
