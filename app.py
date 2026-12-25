"""
app.py
Flask 웹 애플리케이션 — render.com 배포용.
"""
from __future__ import annotations

import json
import logging
import os
import time
import uuid
from pathlib import Path

from flask import (
    Flask, render_template, request, jsonify,
    send_from_directory, Response, stream_with_context,
)
from werkzeug.exceptions import NotFound
from werkzeug.utils import secure_filename

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024  # 100MB

UPLOAD_DIR = Path(os.environ.get("UPLOAD_DIR", "/tmp/translatepdf/uploads"))
OUTPUT_DIR = Path(os.environ.get("OUTPUT_DIR", "/tmp/translatepdf/output"))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {"pdf"}


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return jsonify({"error": "파일이 선택되지 않았습니다."}), 400

    file = request.files["file"]
    if file.filename == "" or not file.filename:
        return jsonify({"error": "파일이 선택되지 않았습니다."}), 400

    if not allowed_file(file.filename):
        return jsonify({"error": "PDF 파일만 업로드할 수 있습니다."}), 400

    file_id = str(uuid.uuid4())
    filename = secure_filename(file.filename)
    save_dir = UPLOAD_DIR / file_id
    save_dir.mkdir(parents=True, exist_ok=True)
    save_path = save_dir / filename
    file.save(str(save_path))

    file_size_kb = save_path.stat().st_size // 1024

    page_count = 0
    try:
        from core.pdf_handler import PDFHandler
        with PDFHandler(save_path) as handler:
            page_count = handler.page_count
    except Exception as exc:
        logger.warning(f"PDF 페이지 수 확인 실패: {exc}")

    return jsonify({
        "file_id": file_id,
        "filename": filename,
        "size_kb": file_size_kb,
        "page_count": page_count,
    })


@app.route("/process", methods=["POST"])
def start_process():
    data = request.get_json()
    if not data or "file_id" not in data:
        return jsonify({"error": "잘못된 요청입니다."}), 400

    file_id = data["file_id"]
    filename = data.get("filename", "")
    upload_path = UPLOAD_DIR / file_id / filename

    if not upload_path.exists():
        return jsonify({"error": "업로드된 파일을 찾을 수 없습니다."}), 404

    task_output_dir = OUTPUT_DIR / file_id
    task_output_dir.mkdir(parents=True, exist_ok=True)

    from web_processor import WebProcessOptions, start_processing

    page_count = data.get("page_count", 9999)
    page_start = max(int(data.get("page_start", 1)) - 1, 0)
    page_end = min(int(data.get("page_end", page_count)) - 1, page_count - 1)

    dpi_map = {0: 150, 1: 200, 2: 300}
    dpi = dpi_map.get(int(data.get("dpi_level", 1)), 200)

    options = WebProcessOptions(
        pdf_path=upload_path,
        output_dir=task_output_dir,
        page_start=page_start,
        page_end=page_end,
        ocr_dpi=dpi,
        use_table_recognition=data.get("use_table", True),
        translator_engine=data.get("engine", "opus"),
        quality_mode=data.get("quality", "fast"),
        translation_mode=data.get("translation_mode", "korean_only"),
        output_hwpx=data.get("output_hwpx", False),
        output_docx=data.get("output_docx", True),
        output_pdf=data.get("output_pdf", False),
    )

    task_id = start_processing(options)
    return jsonify({"task_id": task_id, "file_id": file_id})


@app.route("/progress/<task_id>")
def progress(task_id: str):
    def generate():
        from web_processor import get_task
        while True:
            state = get_task(task_id)
            if state is None:
                yield f"data: {json.dumps({'error': '작업을 찾을 수 없습니다.'})}\n\n"
                break

            payload = {
                "stage": state.stage,
                "progress": state.progress,
                "message": state.message,
                "done": state.done,
            }

            if state.done and state.result:
                r = state.result
                payload["result"] = {
                    "success": r.success,
                    "error_message": r.error_message,
                    "elapsed_seconds": r.elapsed_seconds,
                    "warnings": r.warnings,
                    "failed_pages": r.failed_pages,
                    "files": [
                        {"name": f.name, "size_kb": f.stat().st_size // 1024}
                        for f in r.output_files if f.exists()
                    ],
                }

            yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

            if state.done:
                break
            time.sleep(1)

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.route("/cancel/<task_id>", methods=["POST"])
def cancel_task(task_id: str):
    from web_processor import get_task
    state = get_task(task_id)
    if state:
        state.cancelled = True
        return jsonify({"ok": True})
    return jsonify({"error": "작업을 찾을 수 없습니다."}), 404


@app.route("/download/<file_id>/<filename>")
def download_file(file_id: str, filename: str):
    # secure_filename은 한글을 제거해 "_원문"·"_번역" 파일을 찾지 못한다.
    # OUTPUT_DIR 밖으로 벗어나는 경로는 send_from_directory가 차단한다.
    try:
        return send_from_directory(
            str(OUTPUT_DIR), f"{file_id}/{filename}", as_attachment=True
        )
    except NotFound:
        return jsonify({"error": "파일을 찾을 수 없습니다."}), 404


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
