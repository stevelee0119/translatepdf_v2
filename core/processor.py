"""
core/processor.py
PDF 처리 전체 파이프라인 오케스트레이터.
QThread 기반 비동기 실행, 진행률 시그널 발신.
"""
from __future__ import annotations

import gc
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QThread, Signal  # type: ignore

from core.document_model import Document, Paragraph, Table, ImageBlock
from core.pdf_handler import PDFHandler
from ocr.paddle_ocr import PaddleOCREngine
from translate.base_translator import BaseTranslator
from translate.glossary import Glossary
from translate.opus_translator import OpusMtTranslator
from translate.nllb_translator import NLLBTranslator
from export.docx_writer import DocxWriter
from export.hwpx_writer import HwpxWriter
from export.pdf_writer import PdfWriter

logger = logging.getLogger(__name__)


@dataclass
class ProcessOptions:
    """처리 옵션 묶음."""
    pdf_path: Path
    output_dir: Path
    page_start: int = 0
    page_end: Optional[int] = None   # None = 전체
    ocr_dpi: int = 200
    use_table_recognition: bool = True
    translator_engine: str = "opus"   # "opus" | "nllb"
    quality_mode: str = "fast"        # "fast" | "accurate"
    translation_mode: str = "korean_only"  # "korean_only" | "bilingual"
    output_hwpx: bool = True
    output_docx: bool = True
    output_pdf: bool = False
    ocr_device: str = "cpu"


@dataclass
class ProcessResult:
    """처리 결과."""
    output_files: list[Path] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    failed_pages: list[int] = field(default_factory=list)
    review_tables: list[int] = field(default_factory=list)
    elapsed_seconds: float = 0.0
    success: bool = True
    error_message: str = ""


class ProcessWorker(QThread):
    """
    백그라운드 처리 스레드.
    시그널:
        progress(current_page, total_pages, message)
        stage_changed(stage_name)
        finished(ProcessResult)
        error(str)
    """
    progress = Signal(int, int, str)
    stage_changed = Signal(str)
    finished_result = Signal(object)
    error = Signal(str)

    def __init__(self, options: ProcessOptions) -> None:
        super().__init__()
        self.options = options
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True
        self.requestInterruption()

    def run(self) -> None:
        import sys
        start_time = time.time()
        result = ProcessResult()
        opts = self.options

        try:
            sys.excepthook = self._exception_hook
            # 출력 디렉터리 준비
            opts.output_dir.mkdir(parents=True, exist_ok=True)
            image_save_dir = opts.output_dir / "images"

            # ──────────────────────────────────────────
            # 1. PDF 열기
            # ──────────────────────────────────────────
            self.stage_changed.emit("PDF 분석 중...")
            handler = PDFHandler(opts.pdf_path)
            handler.open()
            total_pages = handler.page_count
            end_page = opts.page_end if opts.page_end is not None else total_pages - 1
            end_page = min(end_page, total_pages - 1)
            doc_meta = handler.get_meta()
            doc = Document(meta=doc_meta)

            # ──────────────────────────────────────────
            # 2. OCR 엔진 준비
            # ──────────────────────────────────────────
            self.stage_changed.emit("OCR 엔진 초기화 중...")
            ocr_engine = PaddleOCREngine(
                device=opts.ocr_device,
                use_table=opts.use_table_recognition,
            )

            # ──────────────────────────────────────────
            # 3. 페이지별 처리
            # ──────────────────────────────────────────
            self.stage_changed.emit("문서 인식 중...")
            processed = 0
            target_pages = end_page - opts.page_start + 1

            for page_idx, has_text, pil_img in handler.iter_pages(
                start=opts.page_start, end=end_page, dpi=opts.ocr_dpi
            ):
                if self._cancelled:
                    result.success = False
                    result.error_message = "사용자가 작업을 취소했습니다."
                    break

                processed += 1
                self.progress.emit(
                    processed, target_pages,
                    f"페이지 {page_idx + 1} / {total_pages} 인식 중"
                )

                try:
                    if has_text:
                        elements = handler.extract_text_elements(page_idx)
                    else:
                        elements = ocr_engine.process_image(pil_img, page_idx, image_save_dir)

                    for elem in elements:
                        doc.add(elem)
                        if hasattr(elem, "needs_review") and elem.needs_review:
                            doc.review_tables.append(page_idx)

                except Exception as exc:
                    logger.warning(f"페이지 {page_idx + 1} 처리 실패: {exc}")
                    doc.failed_pages.append(page_idx)
                    result.warnings.append(f"페이지 {page_idx + 1}: 인식 실패 — {exc}")
                finally:
                    del pil_img

            handler.close()
            gc.collect()

            if not result.success:
                result.elapsed_seconds = time.time() - start_time
                self.finished_result.emit(result)
                return

            # ──────────────────────────────────────────
            # 4. 번역
            # ──────────────────────────────────────────
            self.stage_changed.emit("번역 중...")
            glossary = Glossary()
            glossary.load()

            translator = self._get_translator(opts)
            translator.load_model()

            elements_to_translate = [
                e for e in doc.elements
                if isinstance(e, (Paragraph, Table))
            ]
            total_translate = len(elements_to_translate)

            for t_idx, elem in enumerate(elements_to_translate):
                if self._cancelled:
                    break
                self.progress.emit(
                    t_idx + 1, total_translate,
                    f"번역 중 ({t_idx + 1}/{total_translate})"
                )
                try:
                    self._translate_element(elem, translator, glossary)
                except Exception as exc:
                    page = getattr(elem, "page_index", -1) + 1
                    logger.warning(f"번역 실패 (페이지 {page}, 요소 {t_idx}): {exc}")
                    result.warnings.append(f"페이지 {page}: 번역 실패 — 원문 유지")

            translator.unload_model()
            gc.collect()

            # ──────────────────────────────────────────
            # 5. 문서 생성
            # ──────────────────────────────────────────
            self.stage_changed.emit("문서 생성 중...")
            stem = opts.pdf_path.stem
            output_files = []

            if opts.output_docx:
                docx_writer = DocxWriter()
                original_docx = opts.output_dir / f"{stem}_원문.docx"
                docx_writer.write_original(doc, original_docx)
                output_files.append(original_docx)

                if opts.translation_mode == "korean_only":
                    trans_docx = opts.output_dir / f"{stem}_번역.docx"
                    docx_writer.write_translated(doc, trans_docx)
                    output_files.append(trans_docx)
                else:
                    bilingual_docx = opts.output_dir / f"{stem}_영한병기.docx"
                    docx_writer.write_bilingual(doc, bilingual_docx)
                    output_files.append(bilingual_docx)

            if opts.output_hwpx:
                hwpx_writer = HwpxWriter()
                original_hwpx = opts.output_dir / f"{stem}_원문.hwpx"
                hw_warns = hwpx_writer.write_original(doc, original_hwpx)
                result.warnings.extend(hw_warns)
                output_files.append(original_hwpx)

                if opts.translation_mode == "korean_only":
                    trans_hwpx = opts.output_dir / f"{stem}_번역.hwpx"
                    hw_warns = hwpx_writer.write_translated(doc, trans_hwpx)
                    result.warnings.extend(hw_warns)
                    output_files.append(trans_hwpx)
                else:
                    bilingual_hwpx = opts.output_dir / f"{stem}_영한병기.hwpx"
                    hw_warns = hwpx_writer.write_bilingual(doc, bilingual_hwpx)
                    result.warnings.extend(hw_warns)
                    output_files.append(bilingual_hwpx)

            if opts.output_pdf:
                pdf_writer = PdfWriter()
                original_pdf = opts.output_dir / f"{stem}_원문.pdf"
                result.warnings.extend(pdf_writer.write_original(doc, original_pdf))
                output_files.append(original_pdf)

                if opts.translation_mode == "korean_only":
                    trans_pdf = opts.output_dir / f"{stem}_번역.pdf"
                    pdf_writer.write_translated(doc, trans_pdf)
                    output_files.append(trans_pdf)
                else:
                    bilingual_pdf = opts.output_dir / f"{stem}_영한병기.pdf"
                    pdf_writer.write_bilingual(doc, bilingual_pdf)
                    output_files.append(bilingual_pdf)

            result.output_files = output_files
            result.failed_pages = doc.failed_pages
            result.review_tables = list(set(doc.review_tables))
            result.elapsed_seconds = time.time() - start_time
            result.success = True

        except MemoryError:
            logger.error("메모리 부족으로 처리 중단")
            gc.collect()
            result.success = False
            result.error_message = "메모리 부족: 더 작은 문서로 분할하거나 다른 프로그램을 종료한 후 재시도하세요."
            result.elapsed_seconds = time.time() - start_time
        except Exception as exc:
            logger.exception(f"처리 중 치명적 오류: {exc}")
            result.success = False
            result.error_message = str(exc)
            result.elapsed_seconds = time.time() - start_time

        try:
            self.finished_result.emit(result)
        except RuntimeError:
            logger.error("시그널 발신 실패 — GUI가 이미 종료됨")

    def _exception_hook(self, exc_type, exc_value, exc_tb):
        logger.error(f"처리 스레드 미처리 예외: {exc_type.__name__}: {exc_value}")

    # ------------------------------------------------------------------
    # 헬퍼
    # ------------------------------------------------------------------

    def _get_translator(self, opts: ProcessOptions) -> BaseTranslator:
        if opts.translator_engine == "nllb":
            return NLLBTranslator()
        return OpusMtTranslator()

    def _translate_element(
        self,
        elem,
        translator: BaseTranslator,
        glossary: Glossary,
    ) -> None:
        """단일 요소를 번역한다 (Paragraph 또는 Table)."""
        if isinstance(elem, Paragraph) and elem.text:
            processed, ph_map = glossary.preprocess(elem.text)
            raw_translated = translator.translate(processed)
            elem.translated_text = glossary.postprocess(raw_translated, ph_map)

        elif isinstance(elem, Table):
            for row in elem.cells:
                for cell in row:
                    if cell.text:
                        processed, ph_map = glossary.preprocess(cell.text)
                        raw_translated = translator.translate(processed)
                        cell.translated_text = glossary.postprocess(raw_translated, ph_map)
