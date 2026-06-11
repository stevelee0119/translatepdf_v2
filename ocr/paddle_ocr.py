"""
ocr/paddle_ocr.py
PaddleOCR PPStructureV3를 사용해 페이지 이미지에서
레이아웃·텍스트·표·그림 영역을 인식하고 Document IR로 변환한다.
"""
from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from typing import Optional

from PIL import Image

from core.document_model import (
    CellData,
    DocumentElement,
    HeadingLevel,
    ImageBlock,
    Paragraph,
    Table,
    TextStyle,
)

logger = logging.getLogger(__name__)

# PPStructureV3 레이아웃 타입 → 내부 분류
_TITLE_TYPES = {"title", "section-header", "section_header"}
_TABLE_TYPES = {"table"}
_FIGURE_TYPES = {"figure", "image", "chart"}
_TEXT_TYPES = {"text", "paragraph", "list-item", "list_item", "caption", "footer", "header"}


class PaddleOCREngine:
    """
    PaddleOCR PPStructureV3 래퍼.
    최초 호출 시 모델을 자동 다운로드하고 메모리에 유지한다.
    """

    def __init__(self, device: str = "cpu", use_table: bool = True) -> None:
        self._device = device
        self._use_table = use_table
        self._pipeline = None

    def load(self) -> None:
        """모델 초기화 (최초 1회, 이후 재사용)."""
        if self._pipeline is not None:
            return
        try:
            from paddleocr import PPStructureV3  # type: ignore
        except ImportError as exc:
            raise ImportError(
                "PaddleOCR가 설치되지 않았습니다. "
                "'pip install paddlepaddle paddleocr[doc-parser]' 를 실행하세요."
            ) from exc

        logger.info(f"PPStructureV3 모델 로딩 중... (device={self._device})")
        self._pipeline = PPStructureV3(
            use_doc_orientation_classify=True,
            use_doc_unwarping=True,
            use_textline_orientation=True,
            device=self._device,
        )
        logger.info("PPStructureV3 모델 로딩 완료.")

    def unload(self) -> None:
        self._pipeline = None
        import gc; gc.collect()

    def process_image(
        self,
        pil_image: Image.Image,
        page_index: int,
        image_save_dir: Optional[Path] = None,
    ) -> list[DocumentElement]:
        """
        PIL Image 한 페이지를 분석해 DocumentElement 리스트를 반환한다.
        """
        self.load()

        import numpy as np  # 지연 임포트 (paddleocr 없어도 앱 시작 가능)
        np_image = np.array(pil_image.convert("RGB"))

        try:
            results = list(self._pipeline.predict(np_image))
        except Exception as exc:
            logger.warning(f"페이지 {page_index + 1} OCR 오류: {exc}")
            return []

        elements: list[DocumentElement] = []

        for res in results:
            # PPStructureV3 결과는 dict 또는 result 객체 형태
            if hasattr(res, "res_dict"):
                res = res.res_dict
            if not isinstance(res, dict):
                continue

            layout_items = res.get("layout_det_result", res.get("blocks", []))
            if isinstance(layout_items, dict):
                layout_items = layout_items.get("blocks", [])

            for item in layout_items:
                block_type = str(item.get("label", item.get("type", "text"))).lower()
                block_text = item.get("text", "")
                if isinstance(block_text, list):
                    block_text = "\n".join(str(t) for t in block_text)
                block_text = block_text.strip()

                if block_type in _TITLE_TYPES:
                    lvl = HeadingLevel.H1 if block_type == "title" else HeadingLevel.H2
                    elements.append(Paragraph(
                        page_index=page_index,
                        text=block_text,
                        heading_level=lvl,
                        style=TextStyle(bold=True, font_size=14.0 if lvl == HeadingLevel.H1 else 12.0),
                    ))

                elif block_type in _TABLE_TYPES:
                    tbl = self._parse_table_item(item, page_index)
                    elements.append(tbl)

                elif block_type in _FIGURE_TYPES:
                    img_block = self._extract_image_block(
                        item, pil_image, page_index, image_save_dir
                    )
                    if img_block:
                        elements.append(img_block)

                elif block_type in _TEXT_TYPES or block_text:
                    if block_text:
                        elements.append(Paragraph(
                            page_index=page_index,
                            text=block_text,
                            heading_level=HeadingLevel.BODY,
                            style=TextStyle(),
                        ))

        return elements

    # ------------------------------------------------------------------
    # 내부 헬퍼
    # ------------------------------------------------------------------

    def _parse_table_item(self, item: dict, page_index: int) -> Table:
        """OCR 표 블록을 Table IR로 변환한다."""
        # PPStructureV3는 html 또는 cells 형태로 표를 반환
        html = item.get("html", "")
        cells_raw = item.get("cells", item.get("cell_box_list", []))

        # HTML 파싱이 가능하면 우선 사용
        if html:
            tbl = _html_table_to_ir(html, page_index)
            if tbl:
                return tbl

        # fallback: cells 배열 파싱
        if cells_raw:
            return _cells_array_to_ir(cells_raw, page_index)

        # 최후 fallback: 텍스트 덩어리로 반환
        block_text = item.get("text", "").strip()
        tbl = Table(page_index=page_index, rows=1, cols=1,
                    cells=[[CellData(text=block_text)]])
        tbl.needs_review = True
        return tbl

    def _extract_image_block(
        self,
        item: dict,
        full_page_img: Image.Image,
        page_index: int,
        save_dir: Optional[Path],
    ) -> Optional[ImageBlock]:
        """그림 영역을 crop하여 ImageBlock IR로 변환한다."""
        bbox = item.get("bbox", item.get("box", None))
        if bbox is None:
            return None

        try:
            if isinstance(bbox, (list, tuple)) and len(bbox) >= 4:
                # [x1,y1,x2,y2] or [[x1,y1],[x2,y2],...]
                if isinstance(bbox[0], (list, tuple)):
                    xs = [p[0] for p in bbox]
                    ys = [p[1] for p in bbox]
                    box = (min(xs), min(ys), max(xs), max(ys))
                else:
                    box = (int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3]))
                cropped = full_page_img.crop(box)
            else:
                return None
        except Exception as exc:
            logger.warning(f"그림 crop 실패 (페이지 {page_index + 1}): {exc}")
            return None

        caption = item.get("caption", "")
        img_block = ImageBlock(
            page_index=page_index,
            image=cropped,
            caption=caption or None,
            width_pt=cropped.width * 0.75,
            height_pt=cropped.height * 0.75,
        )

        if save_dir:
            save_dir.mkdir(parents=True, exist_ok=True)
            img_path = save_dir / f"page{page_index + 1:04d}_fig_{id(img_block)}.png"
            cropped.save(img_path)
            img_block.image_path = img_path

        return img_block


# ---------------------------------------------------------------------------
# HTML 표 파싱 헬퍼
# ---------------------------------------------------------------------------

def _html_table_to_ir(html: str, page_index: int) -> Optional[Table]:
    """간단한 HTML <table> 문자열을 Table IR로 변환한다."""
    try:
        from html.parser import HTMLParser

        class TableParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.rows: list[list[CellData]] = []
                self._cur_row: list[CellData] = []
                self._cur_cell_text = ""
                self._in_cell = False
                self._rs = 1
                self._cs = 1

            def handle_starttag(self, tag, attrs):
                if tag in ("td", "th"):
                    self._in_cell = True
                    self._cur_cell_text = ""
                    attr_dict = dict(attrs)
                    self._rs = int(attr_dict.get("rowspan", 1))
                    self._cs = int(attr_dict.get("colspan", 1))
                elif tag == "tr":
                    self._cur_row = []

            def handle_endtag(self, tag):
                if tag in ("td", "th"):
                    self._cur_row.append(CellData(
                        text=self._cur_cell_text.strip(),
                        row_span=self._rs,
                        col_span=self._cs,
                    ))
                    self._in_cell = False
                elif tag == "tr":
                    if self._cur_row:
                        self.rows.append(self._cur_row)

            def handle_data(self, data):
                if self._in_cell:
                    self._cur_cell_text += data

        parser = TableParser()
        parser.feed(html)
        rows = parser.rows
        if not rows:
            return None
        cols = max(len(r) for r in rows)
        return Table(page_index=page_index, rows=len(rows), cols=cols, cells=rows)

    except Exception as exc:
        logger.warning(f"HTML 표 파싱 실패: {exc}")
        return None


def _cells_array_to_ir(cells_raw: list, page_index: int) -> Table:
    """셀 배열에서 Table IR를 구성한다."""
    rows: list[list[CellData]] = []
    cur_row: list[CellData] = []
    prev_y = None

    for cell in cells_raw:
        text = str(cell.get("text", "")).strip()
        bbox = cell.get("bbox", [0, 0, 0, 0])
        y_top = bbox[1] if len(bbox) > 1 else 0
        if prev_y is not None and abs(y_top - prev_y) > 5:
            rows.append(cur_row)
            cur_row = []
        cur_row.append(CellData(text=text))
        prev_y = y_top

    if cur_row:
        rows.append(cur_row)

    cols = max((len(r) for r in rows), default=1)
    tbl = Table(page_index=page_index, rows=len(rows), cols=cols, cells=rows)
    tbl.needs_review = True  # 셀 배열 파싱은 검수 권장
    return tbl
