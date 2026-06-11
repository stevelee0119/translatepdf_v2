"""
ui/pages/step1_file.py
① 파일 선택 단계 — 드래그앤드롭 + 최근 파일 목록 + 미리보기 썸네일.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal  # type: ignore
from PySide6.QtGui import QPixmap, QImage  # type: ignore
from PySide6.QtWidgets import (  # type: ignore
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QFrame, QSizePolicy,
    QScrollArea, QGroupBox,
)

from ui.widgets.drop_zone import DropZone
from ui.styles.theme import DARK_PALETTE as P
from utils.config import AppConfig


class Step1FilePage(QWidget):
    """파일 선택 페이지."""
    files_selected = Signal(list)   # List[Path]

    def __init__(self, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self._config = config
        self._selected_files: list[Path] = []
        self._setup_ui()
        self._load_recent()

    def _setup_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(32, 32, 32, 32)
        root.setSpacing(24)

        # ── 왼쪽: 드롭존 + 최근 파일 ──
        left = QVBoxLayout()
        left.setSpacing(20)

        # 페이지 제목
        title = QLabel("PDF 파일 선택")
        title.setObjectName("title")
        left.addWidget(title)

        subtitle = QLabel("영문 교범·논문 PDF를 선택하거나 아래 영역으로 끌어다 놓으세요.")
        subtitle.setObjectName("subtitle")
        subtitle.setWordWrap(True)
        left.addWidget(subtitle)

        # 드롭존
        self._drop_zone = DropZone(self)
        self._drop_zone.files_dropped.connect(self._on_files_dropped)
        left.addWidget(self._drop_zone)

        # 선택 파일 표시
        self._file_list_label = QLabel("선택된 파일:")
        self._file_list_label.setObjectName("section_title")
        self._file_list_label.hide()
        left.addWidget(self._file_list_label)

        self._file_list = QListWidget(self)
        self._file_list.setMaximumHeight(120)
        self._file_list.hide()
        left.addWidget(self._file_list)

        # 최근 파일
        recent_label = QLabel("최근 작업 파일")
        recent_label.setObjectName("section_title")
        left.addWidget(recent_label)

        self._recent_list = QListWidget(self)
        self._recent_list.setMaximumHeight(140)
        self._recent_list.itemDoubleClicked.connect(self._on_recent_double_click)
        left.addWidget(self._recent_list)

        left.addStretch()

        # 다음 단계 버튼
        next_row = QHBoxLayout()
        next_row.addStretch()
        self._next_btn = QPushButton("다음: 옵션 설정  →")
        self._next_btn.setEnabled(False)
        self._next_btn.setFixedHeight(44)
        self._next_btn.clicked.connect(self._emit_next)
        next_row.addWidget(self._next_btn)
        left.addLayout(next_row)

        root.addLayout(left, 3)

        # ── 오른쪽: 미리보기 썸네일 ──
        right = QVBoxLayout()
        right.setSpacing(12)

        preview_label = QLabel("미리보기")
        preview_label.setObjectName("section_title")
        right.addWidget(preview_label)

        self._preview_area = QScrollArea(self)
        self._preview_area.setWidgetResizable(True)
        self._preview_area.setMinimumWidth(220)
        self._preview_area.setStyleSheet(
            f"QScrollArea {{ background: {P['bg_surface']}; border: 1px solid {P['border']}; border-radius: 8px; }}"
        )

        self._preview_container = QWidget()
        self._preview_layout = QVBoxLayout(self._preview_container)
        self._preview_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._preview_layout.setSpacing(8)
        self._preview_area.setWidget(self._preview_container)
        right.addWidget(self._preview_area)
        root.addLayout(right, 1)

    def _load_recent(self) -> None:
        self._recent_list.clear()
        for path_str in self._config.recent_files:
            p = Path(path_str)
            if p.exists():
                item = QListWidgetItem(f"📄  {p.name}")
                item.setData(Qt.ItemDataRole.UserRole, path_str)
                item.setToolTip(path_str)
                self._recent_list.addItem(item)

    def _on_files_dropped(self, files: list[Path]) -> None:
        self._selected_files = files
        self._drop_zone.set_accepted([f.name for f in files])
        self._update_file_list()
        self._generate_thumbnails()
        self._next_btn.setEnabled(True)

    def _on_recent_double_click(self, item: QListWidgetItem) -> None:
        path_str = item.data(Qt.ItemDataRole.UserRole)
        if path_str:
            self._on_files_dropped([Path(path_str)])

    def _update_file_list(self) -> None:
        self._file_list.clear()
        if self._selected_files:
            self._file_list_label.show()
            self._file_list.show()
            for f in self._selected_files:
                self._file_list.addItem(f"📄  {f.name}  ({f.stat().st_size // 1024:,} KB)")

    def _generate_thumbnails(self) -> None:
        # 이전 썸네일 제거
        for i in reversed(range(self._preview_layout.count())):
            widget = self._preview_layout.itemAt(i).widget()
            if widget:
                widget.deleteLater()

        for pdf_path in self._selected_files[:1]:   # 첫 번째 파일만
            try:
                from core.pdf_handler import PDFHandler
                with PDFHandler(pdf_path) as handler:
                    max_pages = min(handler.page_count, 4)
                    for page_idx in range(max_pages):
                        thumb = handler.render_thumbnail(page_idx, max_width=200)
                        qimg = QImage(
                            thumb.tobytes("raw", "RGB"),
                            thumb.width, thumb.height,
                            QImage.Format.Format_RGB888,
                        )
                        pixmap = QPixmap.fromImage(qimg)
                        lbl = QLabel()
                        lbl.setPixmap(pixmap)
                        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                        lbl.setStyleSheet(
                            f"border: 1px solid {P['border']}; border-radius: 4px; padding: 4px;"
                        )
                        page_lbl = QLabel(f"페이지 {page_idx + 1}")
                        page_lbl.setObjectName("hint")
                        page_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                        self._preview_layout.addWidget(lbl)
                        self._preview_layout.addWidget(page_lbl)
            except Exception:
                no_preview = QLabel("미리보기 불가")
                no_preview.setObjectName("hint")
                self._preview_layout.addWidget(no_preview)

    def _emit_next(self) -> None:
        for f in self._selected_files:
            self._config.add_recent_file(str(f))
        self.files_selected.emit(self._selected_files)

    @property
    def selected_files(self) -> list[Path]:
        return self._selected_files
