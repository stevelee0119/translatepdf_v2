"""
ui/widgets/glossary_dialog.py
용어집 관리 다이얼로그.
영-한 대응어 추가/삭제, CSV 가져오기/내보내기.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt  # type: ignore
from PySide6.QtWidgets import (  # type: ignore
    QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLineEdit, QLabel, QFileDialog, QMessageBox, QHeaderView,
)

from translate.glossary import Glossary


class GlossaryDialog(QDialog):
    """용어집 관리 다이얼로그."""

    def __init__(self, glossary: Glossary, parent=None) -> None:
        super().__init__(parent)
        self._glossary = glossary
        self.setWindowTitle("용어집 관리")
        self.setMinimumSize(560, 480)
        self._setup_ui()
        self._load_table()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # 헤더
        header = QLabel("영-한 전문 용어집")
        header.setObjectName("section_title")
        layout.addWidget(header)

        hint = QLabel(
            "번역 시 영어 용어를 아래 한국어로 자동 치환합니다. "
            "군사·학술 용어를 등록하면 번역 일관성이 높아집니다."
        )
        hint.setWordWrap(True)
        hint.setObjectName("hint")
        layout.addWidget(hint)

        # 테이블
        self._table = QTableWidget(0, 2, self)
        self._table.setHorizontalHeaderLabels(["영어 원문", "한국어 번역"])
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(self._table)

        # 입력 행
        input_row = QHBoxLayout()
        self._en_input = QLineEdit()
        self._en_input.setPlaceholderText("영어 용어 (예: Combined Arms)")
        self._ko_input = QLineEdit()
        self._ko_input.setPlaceholderText("한국어 용어 (예: 제병협동)")
        add_btn = QPushButton("추가")
        add_btn.setFixedWidth(80)
        add_btn.clicked.connect(self._add_term)
        input_row.addWidget(self._en_input)
        input_row.addWidget(self._ko_input)
        input_row.addWidget(add_btn)
        layout.addLayout(input_row)

        # 하단 버튼
        btn_row = QHBoxLayout()
        del_btn = QPushButton("선택 삭제")
        del_btn.setObjectName("danger_btn")
        del_btn.clicked.connect(self._delete_selected)

        import_btn = QPushButton("CSV 가져오기")
        import_btn.setObjectName("secondary")
        import_btn.clicked.connect(self._import_csv)

        export_btn = QPushButton("CSV 내보내기")
        export_btn.setObjectName("secondary")
        export_btn.clicked.connect(self._export_csv)

        save_btn = QPushButton("저장 후 닫기")
        save_btn.clicked.connect(self._save_and_close)

        btn_row.addWidget(del_btn)
        btn_row.addStretch()
        btn_row.addWidget(import_btn)
        btn_row.addWidget(export_btn)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def _load_table(self) -> None:
        self._table.setRowCount(0)
        for en, ko in self._glossary.items():
            row = self._table.rowCount()
            self._table.insertRow(row)
            self._table.setItem(row, 0, QTableWidgetItem(en))
            self._table.setItem(row, 1, QTableWidgetItem(ko))

    def _add_term(self) -> None:
        en = self._en_input.text().strip()
        ko = self._ko_input.text().strip()
        if not en or not ko:
            return
        self._glossary.add(en, ko)
        self._en_input.clear()
        self._ko_input.clear()
        self._load_table()

    def _delete_selected(self) -> None:
        selected_rows = set(item.row() for item in self._table.selectedItems())
        for row in sorted(selected_rows, reverse=True):
            en_item = self._table.item(row, 0)
            if en_item:
                self._glossary.remove(en_item.text())
            self._table.removeRow(row)

    def _import_csv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "CSV 파일 선택", "", "CSV 파일 (*.csv)")
        if path:
            try:
                count = self._glossary.import_csv(Path(path))
                self._load_table()
                QMessageBox.information(self, "가져오기 완료", f"{count}개 용어를 가져왔습니다.")
            except Exception as exc:
                QMessageBox.warning(self, "오류", f"가져오기 실패: {exc}")

    def _export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "CSV 저장", "glossary.csv", "CSV 파일 (*.csv)")
        if path:
            try:
                self._glossary.export_csv(Path(path))
                QMessageBox.information(self, "내보내기 완료", "용어집을 CSV로 저장했습니다.")
            except Exception as exc:
                QMessageBox.warning(self, "오류", f"내보내기 실패: {exc}")

    def _save_and_close(self) -> None:
        self._glossary.save()
        self.accept()
