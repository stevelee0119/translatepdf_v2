"""
export/hwpx_writer.py
Document IR → .hwpx 변환기.
python-hwpx (HwpxDocument API) 기반.
API: HwpxDocument.new() / add_paragraph() / save_to_path()
"""
from __future__ import annotations

import logging
import tempfile
import os
from pathlib import Path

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


class HwpxWriter:
    """Document IR를 .hwpx 파일로 저장하는 클래스."""

    def __init__(self) -> None:
        try:
            from hwpx import HwpxDocument  # type: ignore
            self._HwpxDocument = HwpxDocument
        except ImportError as exc:
            raise ImportError(
                "python-hwpx가 설치되지 않았습니다. 'pip install python-hwpx' 실행."
            ) from exc

    # ------------------------------------------------------------------
    # 공개 메서드
    # ------------------------------------------------------------------

    def write_original(self, doc: Document, output_path: Path) -> list[str]:
        """원문(영어) 단독 hwpx 생성. 반환: 경고 메시지 목록."""
        return self._write(doc, output_path, use_translation=False)

    def write_translated(self, doc: Document, output_path: Path) -> list[str]:
        """한국어 번역본 단독 hwpx 생성."""
        return self._write(doc, output_path, use_translation=True)

    def write_bilingual(self, doc: Document, output_path: Path) -> list[str]:
        """
        영한 병기 hwpx 생성.
        페이지 단위로 영어 섹션 + 구분선 + 한국어 섹션을 순서대로 배치한다.
        """
        warnings: list[str] = []
        hwpx_doc = self._HwpxDocument.new()

        pages: dict[int, list[DocumentElement]] = {}
        for elem in doc.elements:
            pages.setdefault(elem.page_index, []).append(elem)

        sorted_pages = sorted(pages.keys())
        total_pages = len(sorted_pages)

        for page_num, page_idx in enumerate(sorted_pages, 1):
            logger.info(f"hwpx 병기 작성 중: 페이지 {page_num}/{total_pages}")
            try:
                hwpx_doc.add_paragraph(f"── 원문 (p.{page_idx + 1}) ──")
                for elem in pages[page_idx]:
                    w = self._add_element(hwpx_doc, elem, use_translation=False)
                    warnings.extend(w)

                hwpx_doc.add_paragraph("")
                hwpx_doc.add_paragraph("─" * 40)

                hwpx_doc.add_paragraph(f"── 번역 (p.{page_idx + 1}) ──")
                for elem in pages[page_idx]:
                    w = self._add_element(hwpx_doc, elem, use_translation=True)
                    warnings.extend(w)
                hwpx_doc.add_paragraph("")
            except Exception as exc:
                logger.error(f"hwpx 페이지 {page_idx + 1} 작성 실패: {exc}")
                warnings.append(f"페이지 {page_idx + 1}: hwpx 작성 실패 — {exc}")
                try:
                    hwpx_doc.add_paragraph(f"[페이지 {page_idx + 1} 작성 오류]")
                except Exception:
                    pass

        hwpx_doc.save_to_path(str(output_path))
        logger.info(f"영한 병기 hwpx 저장: {output_path}")
        return warnings

    # ------------------------------------------------------------------
    # 내부 구현
    # ------------------------------------------------------------------

    def _write(self, doc: Document, output_path: Path, use_translation: bool) -> list[str]:
        warnings: list[str] = []
        hwpx_doc = self._HwpxDocument.new()

        for elem in doc.elements:
            w = self._add_element(hwpx_doc, elem, use_translation=use_translation)
            warnings.extend(w)

        hwpx_doc.save_to_path(str(output_path))
        label = "원문" if not use_translation else "번역"
        logger.info(f"{label} hwpx 저장: {output_path}")
        return warnings

    def _add_element(
        self,
        hwpx_doc,
        elem: DocumentElement,
        use_translation: bool,
    ) -> list[str]:
        warnings: list[str] = []

        try:
            if isinstance(elem, Paragraph):
                self._add_paragraph(hwpx_doc, elem, use_translation)
            elif isinstance(elem, Table):
                w = self._add_table(hwpx_doc, elem, use_translation)
                warnings.extend(w)
            elif isinstance(elem, ImageBlock):
                w = self._add_image(hwpx_doc, elem)
                warnings.extend(w)
            elif isinstance(elem, PageBreak):
                hwpx_doc.add_paragraph("")   # 페이지 나누기 대체 (빈 줄)
        except Exception as exc:
            warnings.append(f"페이지 {elem.page_index + 1} 요소 추가 실패: {exc}")
            logger.warning(f"hwpx 요소 추가 실패: {exc}")

        return warnings

    def _add_paragraph(self, hwpx_doc, elem: Paragraph, use_translation: bool) -> None:
        text = (
            elem.translated_text
            if use_translation and elem.translated_text
            else elem.text
        )
        if not text:
            return

        # 제목 레벨에 따른 마크다운 스타일 접두사 (python-hwpx는 단순 텍스트 단락만 지원)
        if elem.heading_level == HeadingLevel.H1:
            text = f"【 {text} 】"
        elif elem.heading_level == HeadingLevel.H2:
            text = f"■ {text}"
        elif elem.heading_level in (HeadingLevel.H3, HeadingLevel.H4):
            text = f"▶ {text}"

        hwpx_doc.add_paragraph(text)

    def _add_table(self, hwpx_doc, elem: Table, use_translation: bool) -> list[str]:
        """
        python-hwpx의 표 API를 사용한다.
        API: add_table(rows, cols) → table 객체
        셀 접근: table.cell(row, col).set_text(text)
        """
        warnings: list[str] = []
        if elem.rows == 0 or elem.cols == 0:
            return warnings

        try:
            # python-hwpx 표 생성 API 시도
            if hasattr(hwpx_doc, 'add_table'):
                tbl = hwpx_doc.add_table(elem.rows, elem.cols)
                for r_idx, row in enumerate(elem.cells):
                    for c_idx, cell_data in enumerate(row):
                        text = (
                            cell_data.translated_text
                            if use_translation and cell_data.translated_text
                            else cell_data.text
                        )
                        try:
                            cell = tbl.cell(r_idx, c_idx)
                            if hasattr(cell, 'set_text'):
                                cell.set_text(text or "")
                            elif hasattr(cell, 'add_paragraph'):
                                cell.add_paragraph(text or "")
                        except Exception:
                            pass
            else:
                # 표 API 없는 경우 텍스트 형태로 대체
                self._table_as_text(hwpx_doc, elem, use_translation)
                warnings.append(
                    f"페이지 {elem.page_index + 1}: add_table API 미지원 → 텍스트로 대체"
                )

            if elem.needs_review:
                warnings.append(
                    f"페이지 {elem.page_index + 1}: 복잡한 표 구조 — 검수를 권장합니다."
                )

        except Exception as exc:
            # 표 생성 실패 시 텍스트로 폴백
            self._table_as_text(hwpx_doc, elem, use_translation)
            warnings.append(
                f"페이지 {elem.page_index + 1}: 표 생성 실패 ({exc}), 텍스트로 대체"
            )

        return warnings

    def _table_as_text(self, hwpx_doc, elem: Table, use_translation: bool) -> None:
        """표를 텍스트 그리드 형식으로 단락에 삽입한다."""
        lines = []
        for row in elem.cells:
            cell_texts = []
            for cell in row:
                text = (
                    cell.translated_text
                    if use_translation and cell.translated_text
                    else cell.text
                )
                cell_texts.append(text or "")
            lines.append(" | ".join(cell_texts))
        hwpx_doc.add_paragraph("\n".join(lines))

    def _add_image(self, hwpx_doc, elem: ImageBlock) -> list[str]:
        """
        이미지 삽입 — python-hwpx의 이미지 API가 있으면 사용,
        없으면 캡션 텍스트만 삽입하고 경고를 반환한다.
        """
        warnings: list[str] = []
        img_path = elem.image_path

        # 임시 파일로 저장 (PIL 이미지가 있을 경우)
        temp_path = None
        if img_path is None or not img_path.exists():
            if elem.image is not None:
                tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
                try:
                    elem.image.save(tmp.name)
                    temp_path = tmp.name
                    img_path = Path(tmp.name)
                except Exception as exc:
                    warnings.append(f"페이지 {elem.page_index + 1}: 이미지 임시 저장 실패 ({exc})")
                    return warnings

        # 이미지 삽입 시도
        inserted = False
        if img_path and img_path.exists():
            # python-hwpx의 이미지 삽입 API (버전에 따라 다를 수 있음)
            for method_name in ('add_image', 'insert_image', 'add_picture'):
                if hasattr(hwpx_doc, method_name):
                    try:
                        getattr(hwpx_doc, method_name)(str(img_path))
                        inserted = True
                        break
                    except Exception as exc:
                        logger.debug(f"hwpx.{method_name} 실패: {exc}")

        if not inserted:
            # 이미지 삽입 불가 → 캡션/파일명만 텍스트로 삽입
            caption = elem.caption or (img_path.name if img_path else "이미지")
            hwpx_doc.add_paragraph(f"[이미지: {caption}]")
            if img_path:
                warnings.append(
                    f"페이지 {elem.page_index + 1}: hwpx 이미지 삽입 미지원 "
                    f"→ 이미지 파일 별도 저장됨: {img_path.name}"
                )

        # 캡션 추가
        if elem.caption:
            hwpx_doc.add_paragraph(f"  ▲ {elem.caption}")

        # 임시 파일 삭제
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except Exception:
                pass

        return warnings
