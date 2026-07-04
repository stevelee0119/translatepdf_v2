"""
ui/main_window.py
메인 윈도우 — QStackedWidget 기반 4단계 플로우.
상단 스텝 인디케이터로 현재 위치를 시각적으로 표시한다.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt  # type: ignore
from PySide6.QtGui import QIcon  # type: ignore
from PySide6.QtWidgets import (  # type: ignore
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QFrame, QStackedWidget, QSizePolicy,
)

from core.processor import ProcessOptions, ProcessResult
from translate.glossary import Glossary
from ui.pages.step1_file import Step1FilePage
from ui.pages.step2_options import Step2OptionsPage
from ui.pages.step3_progress import Step3ProgressPage
from ui.pages.step4_result import Step4ResultPage
from ui.styles.theme import DARK_PALETTE as P
from utils.config import AppConfig


STEPS = ["① 파일 선택", "② 옵션 설정", "③ 변환 중", "④ 결과 확인"]


class StepIndicator(QWidget):
    """상단 스텝 인디케이터 위젯."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._labels: list[QLabel] = []
        self._current = 0
        self._setup()

    def _setup(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 12, 24, 12)
        layout.setSpacing(0)

        for idx, step in enumerate(STEPS):
            lbl = QLabel(step)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            self._labels.append(lbl)
            layout.addWidget(lbl)

            if idx < len(STEPS) - 1:
                sep = QLabel("›")
                sep.setAlignment(Qt.AlignmentFlag.AlignCenter)
                sep.setStyleSheet(f"color: {P['text_muted']}; font-size: 18px;")
                layout.addWidget(sep)

        self.set_step(0)

    def set_step(self, index: int) -> None:
        self._current = index
        for idx, lbl in enumerate(self._labels):
            if idx == index:
                lbl.setStyleSheet(
                    f"color: {P['accent']}; font-weight: bold; "
                    f"font-size: 13px; padding: 6px 12px; "
                    f"border-bottom: 2px solid {P['accent']};"
                )
            elif idx < index:
                lbl.setStyleSheet(
                    f"color: {P['success']}; font-size: 13px; padding: 6px 12px;"
                )
            else:
                lbl.setStyleSheet(
                    f"color: {P['text_muted']}; font-size: 13px; padding: 6px 12px;"
                )


class MainWindow(QMainWindow):
    """메인 윈도우."""

    def __init__(self) -> None:
        super().__init__()
        self._config = AppConfig()
        self._glossary = Glossary()
        self._glossary.load()

        self.setWindowTitle("PDF 변환·번역기 — 육군종합행정학교 AI 동아리")
        self.setMinimumSize(1000, 700)
        self.resize(1200, 800)

        self._setup_ui()

    def _setup_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── 헤더 ──
        header = self._make_header()
        root.addWidget(header)

        # 헤더 하단 구분선
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {P['border']};")
        root.addWidget(sep)

        # ── 스텝 인디케이터 ──
        self._step_indicator = StepIndicator()
        self._step_indicator.setStyleSheet(
            f"background-color: {P['bg_surface']};"
        )
        root.addWidget(self._step_indicator)

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet(f"color: {P['border']};")
        root.addWidget(sep2)

        # ── 스택 페이지 ──
        self._stack = QStackedWidget()
        root.addWidget(self._stack)

        self._page1 = Step1FilePage(self._config)
        self._page2 = Step2OptionsPage(self._config, self._glossary)
        self._page3 = Step3ProgressPage()
        self._page4 = Step4ResultPage()

        self._stack.addWidget(self._page1)
        self._stack.addWidget(self._page2)
        self._stack.addWidget(self._page3)
        self._stack.addWidget(self._page4)

        # 시그널 연결
        self._page1.files_selected.connect(self._on_files_selected)
        self._page2.options_ready.connect(self._on_options_ready)
        self._page2.go_back.connect(lambda: self._go_to(0))
        self._page3.process_finished.connect(self._on_process_finished)
        self._page4.restart_requested.connect(self._on_restart)

        self._go_to(0)

    def _make_header(self) -> QWidget:
        header = QWidget()
        header.setStyleSheet(
            f"background: qlineargradient(x1:0, y1:0, x2:1, y2:0, "
            f"stop:0 {P['bg_surface']}, stop:1 {P['bg_card']});"
        )
        layout = QHBoxLayout(header)
        layout.setContentsMargins(24, 16, 24, 16)

        icon_lbl = QLabel("🗂")
        icon_lbl.setStyleSheet("font-size: 28px; background: transparent;")
        layout.addWidget(icon_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        app_name = QLabel("PDF 변환·번역기")
        app_name.setStyleSheet(
            f"font-size: 20px; font-weight: bold; color: {P['text_primary']}; background: transparent;"
        )
        sub = QLabel("영문 PDF → 편집 가능한 한국어 문서 (hwpx·docx)")
        sub.setStyleSheet(
            f"font-size: 11px; color: {P['text_secondary']}; background: transparent;"
        )
        title_col.addWidget(app_name)
        title_col.addWidget(sub)
        layout.addLayout(title_col)
        layout.addStretch()

        org_badge = QLabel("🎖 육군종합행정학교 AI 동아리")
        org_badge.setStyleSheet(
            f"background: {P['bg_card']}; color: {P['accent_hover']}; "
            f"border: 1px solid {P['accent']}; border-radius: 8px; "
            f"padding: 6px 14px; font-size: 12px; font-weight: bold;"
        )
        layout.addWidget(org_badge)

        badge = QLabel("🔒 로컬 처리 — 외부 전송 없음")
        badge.setStyleSheet(
            f"background: {P['bg_card']}; color: {P['success']}; "
            f"border: 1px solid {P['success']}; border-radius: 6px; "
            f"padding: 4px 10px; font-size: 11px;"
        )
        layout.addWidget(badge)

        return header

    # ------------------------------------------------------------------
    # 플로우 제어
    # ------------------------------------------------------------------

    def _go_to(self, index: int) -> None:
        self._stack.setCurrentIndex(index)
        self._step_indicator.set_step(index)

    def _on_files_selected(self, files: list[Path]) -> None:
        self._page2.set_files(files)
        self._go_to(1)

    def _on_options_ready(self, options: ProcessOptions) -> None:
        self._go_to(2)
        self._page3.start(options)

    def _on_process_finished(self, result: ProcessResult) -> None:
        self._page4.set_result(result)
        self._go_to(3)

    def _on_restart(self) -> None:
        self._go_to(0)
