"""
main.py
translatepdf_v2 앱 진입점.
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

# PyInstaller 단일 실행파일에서 리소스 경로 처리
def _base_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).parent


BASE_DIR = _base_path()
sys.path.insert(0, str(BASE_DIR))

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


def main() -> None:
    from PySide6.QtWidgets import QApplication  # type: ignore

    app = QApplication(sys.argv)
    app.setApplicationName("PDF 변환·번역기")
    app.setOrganizationName("JAGC-AI")
    app.setApplicationVersion("1.0.0")

    # High DPI 설정 (PySide6 6.x에서 자동 활성화됨)
    # app.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)

    # 다크 테마 적용
    from ui.styles.theme import apply_theme
    apply_theme(app)

    # 메인 윈도우 표시
    from ui.main_window import MainWindow
    window = MainWindow()
    window.show()

    logger.info("PDF 변환·번역기 시작됨.")
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
