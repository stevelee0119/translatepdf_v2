"""
ocr/paddle_ocr.py
PaddleOCR PPStructureV3를 사용해 페이지 이미지에서
레이아웃·텍스트·표·그림 영역을 인식하고 Document IR로 변환한다.
"""
from __future__ import annotations

import logging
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
_TITLE_TYPES = {"doc_title", "paragraph_title"}
_TABLE_TYPES = {"table"}
_FIGURE_TYPES = {"figure", "image", "chart"}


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
            # paddlepaddle 3.3.x의 oneDNN 실행기 오류(NotImplementedError) 회피
            enable_mkldnn=False,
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

        # 오류는 호출자가 '인식 실패' 페이지로 기록하도록 그대로 전달한다.
        results = list(self._pipeline.predict(np_image))

        elements: list[DocumentElement] = []

        for res in results:
            for block in res["parsing_res_list"]:
                label = block.label
                text = (block.content or "").strip()

                if label in _TITLE_TYPES:
                    lvl = HeadingLevel.H1 if label == "doc_title" else HeadingLevel.H2
                    elements.append(Paragraph(
                        page_index=page_index,
                        text=text,
                        heading_level=lvl,
                        style=TextStyle(bold=True, font_size=14.0 if lvl == HeadingLevel.H1 else 12.0),
                    ))
                elif label in _TABLE_TYPES:
                    elements.append(self._parse_table(text, page_index))
                elif label in _FIGURE_TYPES:
                    img_block = self._extract_image_block(
                        block.bbox, pil_image, page_index, image_save_dir
                    )
                    if img_block:
                        elements.append(img_block)
                elif text:
                    elements.append(Paragraph(
                        page_index=page_index,
                        text=text,
                        heading_level=HeadingLevel.BODY,
                        style=TextStyle(),
                    ))

        return elements

    # ------------------------------------------------------------------
    # 내부 헬퍼
    # ------------------------------------------------------------------

    def _parse_table(self, html: str, page_index: int) -> Table:
        """표 HTML을 Table IR로 변환한다. 해석할 수 없으면 한 칸짜리 표로 보존한다."""
        tbl = _html_table_to_ir(html, page_index)
        if tbl is None:
            tbl = Table(page_index=page_index, rows=1, cols=1, cells=[[CellData(text=html)]])
            tbl.needs_review = True
        return tbl

    def _extract_image_block(
        self,
        bbox,
        full_page_img: Image.Image,
        page_index: int,
        save_dir: Optional[Path],
    ) -> Optional[ImageBlock]:
        """그림 영역을 crop하여 ImageBlock IR로 변환한다."""
        try:
            cropped = full_page_img.crop(tuple(int(v) for v in bbox))
        except Exception as exc:
            logger.warning(f"그림 crop 실패 (페이지 {page_index + 1}): {exc}")
            return None

        img_block = ImageBlock(
            page_index=page_index,
            image=cropped,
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
