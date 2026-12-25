"""
selftest.py
설치본 자가 점검 — 화면 없이 실제 변환·번역을 한 번 수행하고 결과를 JSON으로 남긴다.

    PDF변환번역기.exe --selftest <PDF 경로> <결과 폴더> [--ocr]

빌드된 실행 파일에 필요한 패키지와 데이터가 모두 들어 있는지 확인하는 용도다.
"""
from __future__ import annotations

import json
import re
import traceback
from pathlib import Path

HANGUL = re.compile(r"[가-힣]")


def run_selftest(pdf_path: Path, out_dir: Path, with_ocr: bool) -> int:
    from PySide6.QtCore import QCoreApplication  # type: ignore

    _app = QCoreApplication.instance() or QCoreApplication([])
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {"text": _check(lambda: _convert(pdf_path, out_dir / "text"))}
    if with_ocr:
        report["ocr"] = _check(
            lambda: _convert(_make_scanned_pdf(pdf_path, out_dir / "scan.pdf"), out_dir / "ocr", ocr_dpi=100)
        )
    report["ok"] = all(part["ok"] for part in report.values())
    (out_dir / "selftest.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return 0 if report["ok"] else 1


def _check(step) -> dict:
    try:
        return {"ok": True, **step()}
    except Exception:  # 점검 도구이므로 모든 실패를 보고서에 남긴다
        return {"ok": False, "error": traceback.format_exc()}


def _convert(pdf_path: Path, out_dir: Path, ocr_dpi: int = 200) -> dict:
    """PDF 한 건을 변환·번역하고, 한국어 번역본이 실제로 만들어졌는지 확인한다."""
    from docx import Document  # type: ignore

    from core.processor import ProcessOptions, ProcessWorker

    results = []
    worker = ProcessWorker(ProcessOptions(
        pdf_path=pdf_path, output_dir=out_dir, ocr_dpi=ocr_dpi, output_pdf=True,
    ))
    worker.finished_result.connect(results.append)
    worker.run()

    result = results[0]
    if not result.success:
        raise RuntimeError(result.error_message)
    if result.failed_pages or len(result.output_files) != 6 or result.warnings:
        raise RuntimeError(f"실패 페이지 {result.failed_pages}, 경고 {result.warnings}")

    translated = next(f for f in result.output_files if f.name.endswith("_번역.docx"))
    text = "\n".join(p.text for p in Document(str(translated)).paragraphs)
    if not HANGUL.search(text):
        raise RuntimeError(f"번역본에 한국어가 없습니다: {text[:200]!r}")
    pdf_text = _pdf_text(next(f for f in result.output_files if f.name.endswith("_번역.pdf")))
    if not HANGUL.search(pdf_text):
        raise RuntimeError(f"번역 PDF에 한국어가 없습니다: {pdf_text[:200]!r}")
    return {"files": [f.name for f in result.output_files], "translated": text[:300],
            "warnings": result.warnings}


def _pdf_text(path: Path) -> str:
    import pdfplumber  # type: ignore

    with pdfplumber.open(str(path)) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def _make_scanned_pdf(pdf_path: Path, scan_path: Path) -> Path:
    """텍스트 레이어가 없는(스캔본과 같은) PDF를 만든다."""
    from core.pdf_handler import PDFHandler

    with PDFHandler(pdf_path) as handler:
        handler.render_page(0, dpi=100).convert("RGB").save(str(scan_path), "PDF")
    return scan_path
