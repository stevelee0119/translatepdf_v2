"""
web_processor.py
Qt 의존성 없는 웹용 PDF 처리 파이프라인.
threading 기반 비동기 실행, 콜백으로 진행 상황 전달.
"""
from __future__ import annotations

import gc
import logging
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Callable

from core.document_model import Document, Paragraph, Table, ImageBlock
from core.pdf_handler import PDFHandler
from translate.base_translator import BaseTranslator
from translate.glossary import Glossary
from translate.opus_translator import OpusMtTranslator
from translate.nllb_translator import NLLBTranslator
from export.docx_writer import DocxWriter
from export.hwpx_writer import HwpxWriter
from export.pdf_writer import PdfWriter

try:
    from ocr.paddle_ocr import PaddleOCREngine
    HAS_OCR = True
except ImportError:
    HAS_OCR = False

logger = logging.getLogger(__name__)


@dataclass
class WebProcessOptions:
    pdf_path: Path
    output_dir: Path
    page_start: int = 0
    page_end: Optional[int] = None
    ocr_dpi: int = 200
    use_table_recognition: bool = True
    translator_engine: str = "opus"
    quality_mode: str = "fast"
    translation_mode: str = "korean_only"
    output_hwpx: bool = False
    output_docx: bool = True
    output_pdf: bool = False
    ocr_device: str = "cpu"


@dataclass
class WebProcessResult:
    output_files: list[Path] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    failed_pages: list[int] = field(default_factory=list)
    review_tables: list[int] = field(default_factory=list)
    elapsed_seconds: float = 0.0
    success: bool = True
    error_message: str = ""


class TaskState:
    def __init__(self) -> None:
        self.task_id: str = str(uuid.uuid4())
        self.stage: str = "대기 중"
        self.progress: int = 0
        self.total: int = 100
        self.message: str = ""
        self.done: bool = False
        self.result: Optional[WebProcessResult] = None
        self.cancelled: bool = False


_tasks: dict[str, TaskState] = {}
_translators: dict[str, BaseTranslator] = {}
_translator_lock = threading.Lock()
_job_lock = threading.Lock()


def get_task(task_id: str) -> Optional[TaskState]:
    return _tasks.get(task_id)


def start_processing(options: WebProcessOptions) -> str:
    state = TaskState()
    _tasks[state.task_id] = state

    thread = threading.Thread(
        target=_run_when_idle,
        args=(options, state),
        daemon=True,
    )
    thread.start()
    return state.task_id


def _run_when_idle(opts: WebProcessOptions, state: TaskState) -> None:
    """메모리가 겹쳐 쓰이지 않도록 작업을 한 번에 하나씩 실행한다."""
    state.message = "앞선 작업이 끝나기를 기다리고 있습니다..."
    with _job_lock:
        _run_pipeline(opts, state)


def _run_pipeline(opts: WebProcessOptions, state: TaskState) -> None:
    start_time = time.time()
    result = WebProcessResult()

    try:
        opts.output_dir.mkdir(parents=True, exist_ok=True)
        image_save_dir = opts.output_dir / "images"

        state.stage = "번역 모델 준비 중..."
        state.message = "번역 모델을 준비하고 있습니다..."
        translator = _get_translator(opts.translator_engine)

        state.stage = "PDF 분석 중..."
        state.message = "PDF 파일을 열고 있습니다..."
        handler = PDFHandler(opts.pdf_path)
        handler.open()
        total_pages = handler.page_count
        end_page = opts.page_end if opts.page_end is not None else total_pages - 1
        end_page = min(end_page, total_pages - 1)
        doc_meta = handler.get_meta()
        doc = Document(meta=doc_meta)

        ocr_engine = None
        if HAS_OCR:
            state.stage = "OCR 엔진 초기화 중..."
            state.message = "OCR 엔진을 준비하고 있습니다..."
            ocr_engine = PaddleOCREngine(
                device=opts.ocr_device,
                use_table=opts.use_table_recognition,
            )
        else:
            state.message = "OCR 미설치 — 텍스트 레이어 PDF만 처리 가능"
            result.warnings.append("PaddleOCR 미설치: 이미지 기반 페이지는 건너뜁니다.")

        state.stage = "문서 인식 중..."
        processed = 0
        target_pages = end_page - opts.page_start + 1

        for page_idx, has_text, pil_img in handler.iter_pages(
            start=opts.page_start, end=end_page, dpi=opts.ocr_dpi
        ):
            if state.cancelled:
                result.success = False
                result.error_message = "사용자가 작업을 취소했습니다."
                break

            processed += 1
            state.progress = int(processed / target_pages * 40)
            state.message = f"페이지 {page_idx + 1} / {total_pages} 인식 중"

            try:
                if has_text:
                    elements = handler.extract_text_elements(page_idx)
                elif ocr_engine:
                    elements = ocr_engine.process_image(pil_img, page_idx, image_save_dir)
                else:
                    doc.failed_pages.append(page_idx)
                    result.warnings.append(f"페이지 {page_idx + 1}: OCR 미설치로 건너뜀")
                    continue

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
            state.result = result
            state.done = True
            return

        state.stage = "번역 중..."
        glossary = Glossary()
        glossary.load()

        elements_to_translate = [
            e for e in doc.elements
            if isinstance(e, (Paragraph, Table))
        ]
        total_translate = len(elements_to_translate)

        for t_idx, elem in enumerate(elements_to_translate):
            if state.cancelled:
                break
            state.progress = 40 + int((t_idx + 1) / max(total_translate, 1) * 50)
            state.message = f"번역 중 ({t_idx + 1}/{total_translate})"
            try:
                _translate_element(elem, translator, glossary)
            except Exception as exc:
                page = getattr(elem, "page_index", -1) + 1
                logger.warning(f"번역 실패 (페이지 {page}, 요소 {t_idx}): {exc}")
                result.warnings.append(f"페이지 {page}: 번역 실패 — 원문 유지")

        gc.collect()

        state.stage = "문서 생성 중..."
        state.progress = 90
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
        state.progress = 100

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

    state.result = result
    state.done = True
    state.stage = "완료" if result.success else "오류 발생"


def _get_translator(engine: str) -> BaseTranslator:
    """
    번역기를 한 번만 로딩해 서버가 종료될 때까지 재사용한다.
    로딩 순간에는 모델 크기의 약 2배 메모리가 필요해, 작업마다 다시 올리면
    512MB 서버에서 두 번째 작업부터 강제 종료(OOM)된다.
    """
    with _translator_lock:
        if engine not in _translators:
            translator = NLLBTranslator() if engine == "nllb" else OpusMtTranslator()
            translator.load_model()
            _translators[engine] = translator
        return _translators[engine]


def preload_translator() -> None:
    """메모리 여유가 가장 큰 서버 시작 직후에 기본 번역 모델을 미리 올린다."""
    def load() -> None:
        try:
            _get_translator("opus")
        except Exception as exc:
            logger.warning(f"번역 모델 사전 로딩 실패: {exc}")

    threading.Thread(target=load, daemon=True).start()


def _translate_element(elem, translator: BaseTranslator, glossary: Glossary) -> None:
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
