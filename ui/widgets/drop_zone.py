"""
ui/widgets/drop_zone.py
드래그앤드롭 PDF 업로드 영역 위젯.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal, QPropertyAnimation, QEasingCurve, Property  # type: ignore
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QPainter, QColor, QPen, QFont  # type: ignore
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout, QPushButton, QFileDialog  # type: ignore

from ui.styles.theme import DARK_PALETTE as P


class DropZone(QWidget):
    """
    PDF 파일 드래그앤드롭 영역.
    files_dropped(list[Path]) 시그널로 선택된 파일을 외부에 알린다.
    """
    files_dropped = Signal(list)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._is_hover = False
        self._setup_ui()
        self.setAcceptDrops(True)
        self.setMinimumHeight(200)

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(12)

        self._icon_label = QLabel("📄", self)
        self._icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon_label.setStyleSheet("font-size: 48px; background: transparent;")

        self._main_label = QLabel("PDF 파일을 여기로 끌어다 놓으세요", self)
        self._main_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._main_label.setStyleSheet(
            f"font-size: 16px; font-weight: bold; color: {P['text_primary']}; background: transparent;"
        )

        self._sub_label = QLabel("또는", self)
        self._sub_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._sub_label.setStyleSheet(
            f"font-size: 12px; color: {P['text_muted']}; background: transparent;"
        )

        self._browse_btn = QPushButton("파일 선택하기", self)
        self._browse_btn.setObjectName("secondary")
        self._browse_btn.setFixedWidth(160)
        self._browse_btn.clicked.connect(self._open_file_dialog)

        self._hint_label = QLabel("지원 형식: PDF (텍스트·스캔 모두 가능)", self)
        self._hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._hint_label.setObjectName("hint")
        self._hint_label.setStyleSheet(
            f"font-size: 11px; color: {P['text_muted']}; background: transparent;"
        )

        layout.addWidget(self._icon_label)
        layout.addWidget(self._main_label)
        layout.addWidget(self._sub_label)
        layout.addWidget(self._browse_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._hint_label)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # 배경
        bg_color = QColor(P["bg_hover"] if self._is_hover else P["bg_card"])
        painter.setBrush(bg_color)

        # 점선 테두리
        pen_color = QColor(P["accent"] if self._is_hover else P["border"])
        pen = QPen(pen_color, 2, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 12, 12)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if any(url.toLocalFile().lower().endswith(".pdf") for url in urls):
                event.acceptProposedAction()
                self._is_hover = True
                self.update()
                return
        event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self._is_hover = False
        self.update()

    def dropEvent(self, event: QDropEvent) -> None:
        self._is_hover = False
        self.update()
        urls = event.mimeData().urls()
        pdf_files = [
            Path(url.toLocalFile())
            for url in urls
            if url.toLocalFile().lower().endswith(".pdf")
        ]
        if pdf_files:
            self.files_dropped.emit(pdf_files)

    def _open_file_dialog(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "PDF 파일 선택",
            "",
            "PDF 파일 (*.pdf);;모든 파일 (*)",
        )
        if files:
            self.files_dropped.emit([Path(f) for f in files])

    def set_accepted(self, filenames: list[str]) -> None:
        """파일이 선택됐을 때 UI를 업데이트한다."""
        if not filenames:
            return
        if len(filenames) == 1:
            self._main_label.setText(f"✅  {filenames[0]}")
        else:
            self._main_label.setText(f"✅  {len(filenames)}개 파일 선택됨")
        self._sub_label.setText("옵션 설정 후 변환을 시작하세요")
        self._icon_label.setText("📋")
