"""
ui/styles/theme.py
다크 모드 QSS 테마 및 색상 팔레트 정의.
"""

DARK_PALETTE = {
    "bg_base":      "#0F1117",
    "bg_surface":   "#1A1D27",
    "bg_card":      "#22263A",
    "bg_hover":     "#2C3254",
    "accent":       "#4F8EF7",
    "accent_hover": "#6BA3FF",
    "accent_dark":  "#2D5DB8",
    "success":      "#34C97A",
    "warning":      "#F5A623",
    "danger":       "#E0453A",
    "text_primary": "#E8EAF6",
    "text_secondary":"#9097B8",
    "text_muted":   "#5A6080",
    "border":       "#2E3350",
    "border_accent":"#4F8EF7",
    "progress_bg":  "#1A1D27",
    "progress_fill":"#4F8EF7",
}

P = DARK_PALETTE   # 짧은 별칭


QSS_MAIN = f"""
/* ─── 전역 ─── */
QWidget {{
    background-color: {P['bg_base']};
    color: {P['text_primary']};
    font-family: "Malgun Gothic", "맑은 고딕", "Noto Sans KR", sans-serif;
    font-size: 13px;
}}

/* ─── 메인 윈도우 ─── */
QMainWindow {{
    background-color: {P['bg_base']};
}}

/* ─── 카드 프레임 ─── */
QFrame#card {{
    background-color: {P['bg_card']};
    border: 1px solid {P['border']};
    border-radius: 12px;
    padding: 16px;
}}

/* ─── 버튼 ─── */
QPushButton {{
    background-color: {P['accent']};
    color: white;
    border: none;
    border-radius: 8px;
    padding: 10px 24px;
    font-size: 13px;
    font-weight: bold;
}}
QPushButton:hover {{
    background-color: {P['accent_hover']};
}}
QPushButton:pressed {{
    background-color: {P['accent_dark']};
}}
QPushButton:disabled {{
    background-color: {P['bg_hover']};
    color: {P['text_muted']};
}}
QPushButton#secondary {{
    background-color: transparent;
    border: 1px solid {P['border_accent']};
    color: {P['accent']};
}}
QPushButton#secondary:hover {{
    background-color: {P['bg_hover']};
}}
QPushButton#danger_btn {{
    background-color: {P['danger']};
}}
QPushButton#danger_btn:hover {{
    background-color: #FF5A5A;
}}

/* ─── 입력 필드 ─── */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background-color: {P['bg_surface']};
    border: 1px solid {P['border']};
    border-radius: 6px;
    padding: 8px 12px;
    color: {P['text_primary']};
    selection-background-color: {P['accent']};
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{
    border-color: {P['border_accent']};
}}
QComboBox::drop-down {{
    border: none;
    padding-right: 8px;
}}
QComboBox QAbstractItemView {{
    background-color: {P['bg_card']};
    border: 1px solid {P['border']};
    selection-background-color: {P['accent']};
    color: {P['text_primary']};
    padding: 4px;
}}

/* ─── 슬라이더 ─── */
QSlider::groove:horizontal {{
    height: 6px;
    background: {P['bg_hover']};
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: {P['accent']};
    border: 2px solid {P['accent_hover']};
    width: 18px;
    height: 18px;
    margin: -6px 0;
    border-radius: 9px;
}}
QSlider::sub-page:horizontal {{
    background: {P['accent']};
    border-radius: 3px;
}}

/* ─── 체크박스 / 라디오버튼 ─── */
QCheckBox, QRadioButton {{
    color: {P['text_primary']};
    spacing: 8px;
}}
QCheckBox::indicator, QRadioButton::indicator {{
    width: 18px;
    height: 18px;
    border: 2px solid {P['border']};
    border-radius: 4px;
    background: {P['bg_surface']};
}}
QCheckBox::indicator:checked {{
    background: {P['accent']};
    border-color: {P['accent']};
    image: none;
}}
QRadioButton::indicator {{
    border-radius: 9px;
}}
QRadioButton::indicator:checked {{
    background: {P['accent']};
    border-color: {P['accent_hover']};
}}

/* ─── 프로그레스바 ─── */
QProgressBar {{
    background-color: {P['progress_bg']};
    border: 1px solid {P['border']};
    border-radius: 8px;
    height: 16px;
    text-align: center;
    color: {P['text_primary']};
    font-size: 11px;
}}
QProgressBar::chunk {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 {P['accent']}, stop:1 {P['accent_hover']});
    border-radius: 8px;
}}

/* ─── 스크롤바 ─── */
QScrollBar:vertical {{
    background: {P['bg_surface']};
    width: 8px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical {{
    background: {P['border']};
    border-radius: 4px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background: {P['text_muted']};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}

/* ─── 테이블 ─── */
QTableWidget {{
    background-color: {P['bg_surface']};
    border: 1px solid {P['border']};
    gridline-color: {P['border']};
    alternate-background-color: {P['bg_card']};
    border-radius: 8px;
}}
QTableWidget::item:selected {{
    background-color: {P['accent_dark']};
}}
QHeaderView::section {{
    background-color: {P['bg_card']};
    color: {P['text_secondary']};
    border: none;
    border-bottom: 1px solid {P['border']};
    padding: 8px;
    font-weight: bold;
    font-size: 12px;
}}

/* ─── 레이블 ─── */
QLabel#title {{
    font-size: 24px;
    font-weight: bold;
    color: {P['text_primary']};
}}
QLabel#subtitle {{
    font-size: 13px;
    color: {P['text_secondary']};
}}
QLabel#section_title {{
    font-size: 14px;
    font-weight: bold;
    color: {P['text_primary']};
}}
QLabel#hint {{
    font-size: 11px;
    color: {P['text_muted']};
}}
QLabel#success {{
    color: {P['success']};
    font-weight: bold;
}}
QLabel#warning_label {{
    color: {P['warning']};
}}
QLabel#error_label {{
    color: {P['danger']};
}}

/* ─── 구분선 ─── */
QFrame[frameShape="4"], QFrame[frameShape="5"] {{
    color: {P['border']};
    max-height: 1px;
}}

/* ─── 탭 ─── */
QTabBar::tab {{
    background: {P['bg_surface']};
    color: {P['text_secondary']};
    border: 1px solid {P['border']};
    border-bottom: none;
    padding: 8px 20px;
    border-radius: 6px 6px 0 0;
}}
QTabBar::tab:selected {{
    background: {P['bg_card']};
    color: {P['text_primary']};
    border-color: {P['border_accent']};
}}

/* ─── 텍스트 에디트 ─── */
QTextEdit, QPlainTextEdit {{
    background-color: {P['bg_surface']};
    border: 1px solid {P['border']};
    border-radius: 6px;
    color: {P['text_primary']};
    padding: 8px;
}}

/* ─── 스피너(QSpinBox) 버튼 ─── */
QSpinBox::up-button, QSpinBox::down-button {{
    background: {P['bg_hover']};
    border: none;
    width: 18px;
    border-radius: 3px;
}}
"""


def apply_theme(app) -> None:
    """QApplication에 다크 테마를 적용한다."""
    from PySide6.QtGui import QPalette, QColor, QFont  # type: ignore
    from PySide6.QtCore import Qt  # type: ignore

    app.setStyleSheet(QSS_MAIN)

    # 기본 팔레트도 다크로 설정 (다이얼로그 등)
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(P["bg_base"]))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(P["text_primary"]))
    palette.setColor(QPalette.ColorRole.Base, QColor(P["bg_surface"]))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(P["bg_card"]))
    palette.setColor(QPalette.ColorRole.Text, QColor(P["text_primary"]))
    palette.setColor(QPalette.ColorRole.Button, QColor(P["bg_card"]))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(P["text_primary"]))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(P["accent"]))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("white"))
    app.setPalette(palette)

    # 앱 폰트
    font = QFont("맑은 고딕", 10)
    app.setFont(font)
