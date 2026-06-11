"""
ui/pages/step4_result.py
④ 결과 확인 단계 — 생성 파일 목록·열기·검수 권장 요약.
"""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, Signal  # type: ignore
from PySide6.QtWidgets import (  # type: ignore
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QFrame, QTextEdit,
)

from core.processor import ProcessResult
from ui.styles.theme import DARK_PALETTE as P


class Step4ResultPage(QWidget):
    """결과 확인 페이지."""
    restart_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._result: ProcessResult | None = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(48, 40, 48, 40)
        layout.setSpacing(20)

        # 제목
        self._title_label = QLabel("변환 완료!")
        self._title_label.setObjectName("title")
        self._title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._title_label)

        self._summary_label = QLabel("")
        self._summary_label.setObjectName("subtitle")
        self._summary_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._summary_label)

        layout.addWidget(self._make_sep())

        # 생성 파일 목록
        files_title = QLabel("생성된 파일")
        files_title.setObjectName("section_title")
        layout.addWidget(files_title)

        self._file_list = QListWidget()
        self._file_list.setMaximumHeight(180)
        self._file_list.itemDoubleClicked.connect(self._open_file)
        layout.addWidget(self._file_list)

        btn_row = QHBoxLayout()
        self._open_folder_btn = QPushButton("📂  폴더 열기")
        self._open_folder_btn.setObjectName("secondary")
        self._open_folder_btn.clicked.connect(self._open_folder)
        self._open_file_btn = QPushButton("📄  선택 파일 열기")
        self._open_file_btn.setObjectName("secondary")
        self._open_file_btn.clicked.connect(self._open_selected_file)
        btn_row.addWidget(self._open_folder_btn)
        btn_row.addWidget(self._open_file_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        layout.addWidget(self._make_sep())

        # 검수 권장 항목
        review_title = QLabel("⚠  검수 권장 항목")
        review_title.setObjectName("section_title")
        layout.addWidget(review_title)

        self._review_text = QTextEdit()
        self._review_text.setReadOnly(True)
        self._review_text.setMaximumHeight(140)
        self._review_text.setStyleSheet(
            f"QTextEdit {{ background: {P['bg_surface']}; color: {P['text_secondary']}; "
            f"border: 1px solid {P['border']}; border-radius: 6px; font-size: 11px; }}"
        )
        layout.addWidget(self._review_text)

        layout.addStretch()

        # 다시 시작 버튼
        restart_row = QHBoxLayout()
        restart_row.addStretch()
        restart_btn = QPushButton("🔄  새 파일 변환하기")
        restart_btn.setFixedHeight(44)
        restart_btn.clicked.connect(self.restart_requested)
        restart_row.addWidget(restart_btn)
        layout.addLayout(restart_row)

    def set_result(self, result: ProcessResult) -> None:
        self._result = result
        self._file_list.clear()
        self._review_text.clear()

        if result.success:
            self._title_label.setText("✅  변환 완료!")
            self._title_label.setStyleSheet(
                f"color: {P['success']}; font-size: 24px; font-weight: bold;"
            )
            elapsed_m = int(result.elapsed_seconds // 60)
            elapsed_s = int(result.elapsed_seconds % 60)
            self._summary_label.setText(
                f"{len(result.output_files)}개 파일 생성 완료  |  소요 시간: {elapsed_m}:{elapsed_s:02d}"
            )
        else:
            self._title_label.setText("❌  변환 실패")
            self._title_label.setStyleSheet(
                f"color: {P['danger']}; font-size: 24px; font-weight: bold;"
            )
            self._summary_label.setText(result.error_message or "알 수 없는 오류")
            return

        # 파일 목록
        for f_path in result.output_files:
            size_kb = f_path.stat().st_size // 1024 if f_path.exists() else 0
            item = QListWidgetItem(f"📄  {f_path.name}  ({size_kb:,} KB)")
            item.setData(Qt.ItemDataRole.UserRole, str(f_path))
            self._file_list.addItem(item)

        # 검수 권장
        review_lines = []
        if result.failed_pages:
            review_lines.append(
                f"• 인식 실패 페이지: {', '.join(str(p + 1) for p in result.failed_pages)} — 직접 확인 필요"
            )
        if result.review_tables:
            pages_str = ", ".join(str(p + 1) for p in sorted(set(result.review_tables)))
            review_lines.append(
                f"• 복잡한 표 감지 페이지: {pages_str} — 표 구조를 수동으로 검토하세요"
            )
        for warn in result.warnings[:5]:
            review_lines.append(f"• {warn}")
        if not review_lines:
            review_lines.append("✅ 특이 사항 없음")
        self._review_text.setPlainText("\n".join(review_lines))

    def _open_folder(self) -> None:
        if self._result and self._result.output_files:
            folder = self._result.output_files[0].parent
            os.startfile(str(folder))

    def _open_selected_file(self) -> None:
        item = self._file_list.currentItem()
        if item:
            path_str = item.data(Qt.ItemDataRole.UserRole)
            if path_str:
                os.startfile(path_str)

    def _open_file(self, item: QListWidgetItem) -> None:
        path_str = item.data(Qt.ItemDataRole.UserRole)
        if path_str:
            os.startfile(path_str)

    def _make_sep(self) -> QFrame:
        f = QFrame()
        f.setFrameShape(QFrame.Shape.HLine)
        return f
