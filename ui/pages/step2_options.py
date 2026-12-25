"""
ui/pages/step2_options.py
② 옵션 설정 단계.
PRD 요구사항: 기술 용어를 평이한 표현으로 노출.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal  # type: ignore
from PySide6.QtWidgets import (  # type: ignore
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QCheckBox, QRadioButton, QButtonGroup, QSlider,
    QSpinBox, QLineEdit, QFileDialog, QFrame, QScrollArea,
)

from core.processor import ProcessOptions
from translate.glossary import Glossary
from ui.styles.theme import DARK_PALETTE as P
from ui.widgets.glossary_dialog import GlossaryDialog
from utils.config import AppConfig
from utils.model_manager import ModelManager, MODELS


def _sep() -> QFrame:
    f = QFrame()
    f.setFrameShape(QFrame.Shape.HLine)
    return f


class Step2OptionsPage(QWidget):
    """옵션 설정 페이지."""
    options_ready = Signal(object)   # ProcessOptions
    go_back = Signal()

    def __init__(self, config: AppConfig, glossary: Glossary, parent=None) -> None:
        super().__init__(parent)
        self._config = config
        self._glossary = glossary
        self._pdf_files: list[Path] = []
        self._setup_ui()

    def set_files(self, files: list[Path]) -> None:
        self._pdf_files = files
        label = files[0].name if len(files) == 1 else f"{len(files)}개 파일"
        self._file_label.setText(f"파일: {label}")

        # 총 페이지 수 읽기
        try:
            from core.pdf_handler import PDFHandler
            with PDFHandler(files[0]) as h:
                total = h.page_count
            self._page_end.setMaximum(total)
            self._page_end.setValue(total)
            self._page_start.setMaximum(total)
            self._total_pages_label.setText(f"(총 {total}페이지)")
        except Exception:
            self._total_pages_label.setText("")

    def _setup_ui(self) -> None:
        # 스크롤 영역으로 감싸기
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner_widget = QWidget()
        layout = QVBoxLayout(inner_widget)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(20)
        scroll.setWidget(inner_widget)
        outer.addWidget(scroll)

        # 제목
        title = QLabel("변환 옵션 설정")
        title.setObjectName("title")
        layout.addWidget(title)

        self._file_label = QLabel("")
        self._file_label.setObjectName("subtitle")
        layout.addWidget(self._file_label)

        layout.addWidget(_sep())

        # ── A. 출력 형식 ──
        layout.addWidget(self._make_section_title("📄  출력 형식"))
        fmt_row = QHBoxLayout()
        self._chk_hwpx = QCheckBox("hwpx (한/글 호환)")
        self._chk_hwpx.setChecked(self._config.output_format_hwpx)
        self._chk_docx = QCheckBox("docx (Word 호환)")
        self._chk_docx.setChecked(self._config.output_format_docx)
        fmt_row.addWidget(self._chk_hwpx)
        self._chk_pdf = QCheckBox("pdf (보기·인쇄용)")
        self._chk_pdf.setChecked(self._config.output_format_pdf)
        fmt_row.addWidget(self._chk_docx)
        fmt_row.addWidget(self._chk_pdf)
        fmt_row.addStretch()
        layout.addLayout(fmt_row)
        layout.addWidget(QLabel("  ✦ 이미지가 많은 문서는 docx를 권장합니다.", objectName="hint"))

        layout.addWidget(_sep())

        # ── B. 번역 출력 방식 ──
        layout.addWidget(self._make_section_title("🌐  번역 출력 방식"))
        self._radio_group = QButtonGroup(self)
        self._radio_ko = QRadioButton("한국어 번역본만 생성")
        self._radio_bilingual = QRadioButton("원문 함께 보기  (왼쪽: 영어 / 오른쪽: 한국어 대조)")
        if self._config.translation_mode == "bilingual":
            self._radio_bilingual.setChecked(True)
        else:
            self._radio_ko.setChecked(True)
        self._radio_group.addButton(self._radio_ko, 0)
        self._radio_group.addButton(self._radio_bilingual, 1)
        layout.addWidget(self._radio_ko)
        layout.addWidget(self._radio_bilingual)
        layout.addWidget(QLabel(
            "  ✦ '원문 함께 보기'는 페이지 단위로 영어·한국어를 나란히 배치합니다.",
            objectName="hint"
        ))

        layout.addWidget(_sep())

        # ── C. 번역 품질/속도 ──
        layout.addWidget(self._make_section_title("⚡  번역 품질 / 속도"))
        quality_row = QHBoxLayout()
        quality_row.addWidget(QLabel("빠른 번역"))
        self._quality_slider = QSlider(Qt.Orientation.Horizontal)
        self._quality_slider.setRange(0, 1)
        self._quality_slider.setValue(0 if self._config.quality_mode == "fast" else 1)
        self._quality_slider.setTickInterval(1)
        self._quality_slider.valueChanged.connect(self._on_quality_changed)
        quality_row.addWidget(self._quality_slider)
        quality_row.addWidget(QLabel("정확한 번역"))
        layout.addLayout(quality_row)
        self._quality_hint = QLabel(self._get_quality_hint(self._quality_slider.value()))
        self._quality_hint.setObjectName("hint")
        self._quality_hint.setWordWrap(True)
        layout.addWidget(self._quality_hint)

        # 번역 엔진 표시 (읽기 전용)
        self._engine_label = QLabel()
        self._engine_label.setObjectName("hint")
        self._update_engine_label()
        layout.addWidget(self._engine_label)

        layout.addWidget(_sep())

        # ── D. 표를 표로 살리기 ──
        layout.addWidget(self._make_section_title("🗂  표 인식"))
        self._chk_table = QCheckBox("표를 표로 살리기  (끄면 표가 이미지로 저장됩니다)")
        self._chk_table.setChecked(self._config.use_table_recognition)
        layout.addWidget(self._chk_table)
        layout.addWidget(QLabel(
            "  ✦ 켜면 셀을 편집할 수 있는 실제 표로 변환합니다. 복잡한 표는 검수가 필요할 수 있습니다.",
            objectName="hint"
        ))

        layout.addWidget(_sep())

        # ── E. 문서 인식 정밀도 (DPI) ──
        layout.addWidget(self._make_section_title("🔍  문서 인식 정밀도"))
        dpi_row = QHBoxLayout()
        dpi_row.addWidget(QLabel("낮음(빠름)"))
        self._dpi_slider = QSlider(Qt.Orientation.Horizontal)
        self._dpi_slider.setRange(0, 2)   # 0=150, 1=200, 2=300
        _dpi_map = {150: 0, 200: 1, 300: 2}
        self._dpi_slider.setValue(_dpi_map.get(self._config.ocr_dpi, 1))
        self._dpi_slider.setTickInterval(1)
        self._dpi_slider.valueChanged.connect(self._on_dpi_changed)
        dpi_row.addWidget(self._dpi_slider)
        dpi_row.addWidget(QLabel("높음(정밀)"))
        layout.addLayout(dpi_row)
        self._dpi_hint = QLabel(self._get_dpi_hint(self._dpi_slider.value()))
        self._dpi_hint.setObjectName("hint")
        layout.addWidget(self._dpi_hint)

        layout.addWidget(_sep())

        # ── F. 페이지 범위 ──
        layout.addWidget(self._make_section_title("📑  변환할 페이지 범위"))
        page_row = QHBoxLayout()
        page_row.addWidget(QLabel("시작 페이지:"))
        self._page_start = QSpinBox()
        self._page_start.setMinimum(1)
        self._page_start.setValue(1)
        self._page_start.setFixedWidth(80)
        page_row.addWidget(self._page_start)
        page_row.addWidget(QLabel("  끝 페이지:"))
        self._page_end = QSpinBox()
        self._page_end.setMinimum(1)
        self._page_end.setValue(9999)
        self._page_end.setFixedWidth(80)
        page_row.addWidget(self._page_end)
        self._total_pages_label = QLabel("")
        self._total_pages_label.setObjectName("hint")
        page_row.addWidget(self._total_pages_label)
        page_row.addStretch()
        layout.addLayout(page_row)

        layout.addWidget(_sep())

        # ── G. 출력 폴더 ──
        layout.addWidget(self._make_section_title("📁  저장 폴더"))
        folder_row = QHBoxLayout()
        self._folder_edit = QLineEdit(str(self._config.output_dir))
        folder_row.addWidget(self._folder_edit)
        browse_btn = QPushButton("찾아보기")
        browse_btn.setObjectName("secondary")
        browse_btn.setFixedWidth(90)
        browse_btn.clicked.connect(self._browse_folder)
        folder_row.addWidget(browse_btn)
        layout.addLayout(folder_row)

        layout.addWidget(_sep())

        # ── H. 용어집 ──
        glossary_row = QHBoxLayout()
        glossary_row.addWidget(QLabel("전문 용어집:"))
        glossary_count_lbl = QLabel(f"  {len(self._glossary)}개 등록됨")
        glossary_count_lbl.setObjectName("hint")
        self._glossary_count_lbl = glossary_count_lbl
        glossary_row.addWidget(glossary_count_lbl)
        glossary_btn = QPushButton("📚  용어집 관리")
        glossary_btn.setObjectName("secondary")
        glossary_btn.setFixedWidth(140)
        glossary_btn.clicked.connect(self._open_glossary)
        glossary_row.addStretch()
        glossary_row.addWidget(glossary_btn)
        layout.addLayout(glossary_row)

        layout.addStretch()

        # ── 하단 버튼 ──
        btn_row = QHBoxLayout()
        back_btn = QPushButton("← 파일 다시 선택")
        back_btn.setObjectName("secondary")
        back_btn.clicked.connect(self.go_back)
        btn_row.addWidget(back_btn)
        btn_row.addStretch()
        start_btn = QPushButton("▶  변환·번역 시작")
        start_btn.setFixedHeight(44)
        start_btn.clicked.connect(self._emit_options)
        btn_row.addWidget(start_btn)
        layout.addLayout(btn_row)

    # ------------------------------------------------------------------
    # 헬퍼
    # ------------------------------------------------------------------

    def _make_section_title(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("section_title")
        return lbl

    def _get_quality_hint(self, val: int) -> str:
        if val == 0:
            return "  ✦ 빠른 모드: opus-mt 번역 엔진 (~210MB). 속도 우선, 전문용어 정확도는 보통."
        return "  ✦ 정확 모드: NLLB-200 번역 엔진 (~1.2GB). 속도 느림, 전문용어 처리 우수."

    def _get_dpi_hint(self, val: int) -> str:
        labels = ["  ✦ 150 DPI — 빠른 처리, 작은 글씨는 부정확할 수 있음.",
                  "  ✦ 200 DPI — 기본값. 속도와 정확도의 균형.",
                  "  ✦ 300 DPI — 최고 정밀도, 처리 시간 증가."]
        return labels[val]

    def _on_quality_changed(self, val: int) -> None:
        self._quality_hint.setText(self._get_quality_hint(val))
        self._update_engine_label()

    def _on_dpi_changed(self, val: int) -> None:
        self._dpi_hint.setText(self._get_dpi_hint(val))

    def _update_engine_label(self) -> None:
        engine = "nllb" if self._quality_slider.value() == 1 else "opus"
        info = MODELS.get(engine, {})
        mm = ModelManager()
        downloaded = mm.is_downloaded(engine)
        status = "✅ 로컬에 있음" if downloaded else "⬇ 첫 실행 시 자동 다운로드"
        self._engine_label.setText(
            f"  ✦ 번역 엔진: {info.get('description', engine)}  |  {status}"
        )

    def _browse_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "저장 폴더 선택", str(self._config.output_dir))
        if folder:
            self._folder_edit.setText(folder)

    def _open_glossary(self) -> None:
        dlg = GlossaryDialog(self._glossary, self)
        dlg.exec()
        self._glossary_count_lbl.setText(f"  {len(self._glossary)}개 등록됨")

    def _emit_options(self) -> None:
        if not self._pdf_files:
            return
        _dpi_values = [150, 200, 300]
        dpi = _dpi_values[self._dpi_slider.value()]
        engine = "nllb" if self._quality_slider.value() == 1 else "opus"
        mode = "fast" if self._quality_slider.value() == 0 else "accurate"

        opts = ProcessOptions(
            pdf_path=self._pdf_files[0],
            output_dir=Path(self._folder_edit.text()),
            page_start=self._page_start.value() - 1,
            page_end=self._page_end.value() - 1,
            ocr_dpi=dpi,
            use_table_recognition=self._chk_table.isChecked(),
            translator_engine=engine,
            quality_mode=mode,
            translation_mode="bilingual" if self._radio_bilingual.isChecked() else "korean_only",
            output_hwpx=self._chk_hwpx.isChecked(),
            output_docx=self._chk_docx.isChecked(),
            output_pdf=self._chk_pdf.isChecked(),
        )

        # 설정 저장
        self._config.output_dir = opts.output_dir
        self._config.translator_engine = engine
        self._config.quality_mode = mode
        self._config.translation_mode = opts.translation_mode
        self._config.ocr_dpi = dpi
        self._config.use_table_recognition = opts.use_table_recognition
        self._config.output_format_hwpx = opts.output_hwpx
        self._config.output_format_docx = opts.output_docx
        self._config.output_format_pdf = opts.output_pdf
        self._config.save()

        self.options_ready.emit(opts)
