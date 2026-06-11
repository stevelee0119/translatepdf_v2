"""
ui/pages/step3_progress.py
③ 변환·번역 실행 단계 — 진행률·단계 안내·취소 버튼.
"""
from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer, Signal  # type: ignore
from PySide6.QtWidgets import (  # type: ignore
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QProgressBar, QFrame, QTextEdit,
)

from core.processor import ProcessOptions, ProcessResult, ProcessWorker
from ui.styles.theme import DARK_PALETTE as P


class Step3ProgressPage(QWidget):
    """처리 진행 페이지."""
    process_finished = Signal(object)   # ProcessResult
    go_back = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._worker: ProcessWorker | None = None
        self._start_time: float = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_elapsed)
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(48, 48, 48, 48)
        layout.setSpacing(24)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # 제목
        title = QLabel("변환·번역 진행 중")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # 현재 단계 레이블
        self._stage_label = QLabel("준비 중...")
        self._stage_label.setObjectName("section_title")
        self._stage_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._stage_label)

        # 전체 진행률 바
        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._progress_bar.setFixedHeight(24)
        layout.addWidget(self._progress_bar)

        # 페이지 진행 상세
        self._page_label = QLabel("")
        self._page_label.setObjectName("hint")
        self._page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._page_label)

        # 경과 시간
        elapsed_row = QHBoxLayout()
        elapsed_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._elapsed_label = QLabel("경과 시간: 0:00")
        self._elapsed_label.setObjectName("hint")
        elapsed_row.addWidget(self._elapsed_label)
        layout.addLayout(elapsed_row)

        layout.addWidget(self._make_sep())

        # 처리 로그
        log_title = QLabel("처리 로그")
        log_title.setObjectName("section_title")
        layout.addWidget(log_title)

        self._log_text = QTextEdit()
        self._log_text.setReadOnly(True)
        self._log_text.setMaximumHeight(200)
        self._log_text.setStyleSheet(
            f"QTextEdit {{ background: {P['bg_surface']}; color: {P['text_secondary']}; "
            f"border: 1px solid {P['border']}; border-radius: 6px; font-size: 11px; }}"
        )
        layout.addWidget(self._log_text)

        layout.addStretch()

        # 취소 버튼
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self._cancel_btn = QPushButton("⏹  작업 취소")
        self._cancel_btn.setObjectName("danger_btn")
        self._cancel_btn.setFixedWidth(160)
        self._cancel_btn.clicked.connect(self._cancel)
        btn_row.addWidget(self._cancel_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

    def start(self, options: ProcessOptions) -> None:
        """처리 워커를 시작한다."""
        self._log_text.clear()
        self._progress_bar.setValue(0)
        self._stage_label.setText("초기화 중...")
        self._page_label.setText("")
        self._cancel_btn.setEnabled(True)
        self._start_time = time.time()
        self._timer.start(1000)

        self._worker = ProcessWorker(options)
        self._worker.progress.connect(self._on_progress)
        self._worker.stage_changed.connect(self._on_stage_changed)
        self._worker.finished_result.connect(self._on_finished)
        self._worker.start()

    def _cancel(self) -> None:
        self._cancel_btn.setEnabled(False)
        if self._worker:
            self._worker.cancel()
        self._log("⚠ 취소 요청 중...")

    def _on_progress(self, current: int, total: int, message: str) -> None:
        pct = int(current / total * 100) if total else 0
        self._progress_bar.setValue(pct)
        self._page_label.setText(message)
        self._log(message)

    def _on_stage_changed(self, stage: str) -> None:
        self._stage_label.setText(stage)
        self._log(f"▶ {stage}")

    def _on_finished(self, result: ProcessResult) -> None:
        self._timer.stop()
        self._cancel_btn.setEnabled(False)
        self._progress_bar.setValue(100)

        if result.success:
            self._stage_label.setText("✅  완료!")
            self._log("━━ 처리 완료 ━━")
        else:
            self._stage_label.setText("❌  오류 발생")
            self._log(f"오류: {result.error_message}")

        for w in result.warnings:
            self._log(f"⚠ {w}")

        self.process_finished.emit(result)

    def _update_elapsed(self) -> None:
        elapsed = int(time.time() - self._start_time)
        m, s = divmod(elapsed, 60)
        self._elapsed_label.setText(f"경과 시간: {m}:{s:02d}")

    def _log(self, message: str) -> None:
        self._log_text.append(message)
        # 자동 스크롤
        scrollbar = self._log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def _make_sep(self) -> QFrame:
        f = QFrame()
        f.setFrameShape(QFrame.Shape.HLine)
        return f
