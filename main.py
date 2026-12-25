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

def _setup_logging() -> None:
    handlers: list[logging.Handler] = []
    if getattr(sys, "frozen", False):
        # 창 모드 실행 파일에는 콘솔이 없어 sys.stdout/stderr가 None이다.
        # 그대로 두면 모델 다운로드 진행 표시(tqdm)가 오류를 낸다 → 로그 파일로 보낸다.
        from utils.model_manager import MODEL_CACHE_DIR
        log_path = MODEL_CACHE_DIR.parent / "app.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        stream = open(log_path, "w", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or stream
        sys.stderr = sys.stderr or stream
        handlers.append(logging.StreamHandler(stream))
    else:
        handlers.append(logging.StreamHandler(sys.stdout))
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=handlers,
    )


_setup_logging()
logger = logging.getLogger(__name__)


def main() -> None:
    if "--selftest" in sys.argv:
        from selftest import run_selftest
        args = sys.argv[sys.argv.index("--selftest") + 1:]
        sys.exit(run_selftest(Path(args[0]), Path(args[1]), with_ocr="--ocr" in args))

    from PySide6.QtWidgets import QApplication  # type: ignore

    app = QApplication(sys.argv)
    app.setApplicationName("PDF 변환·번역기")
    app.setOrganizationName("JAGC-AI")
    app.setApplicationVersion("1.1.0")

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
