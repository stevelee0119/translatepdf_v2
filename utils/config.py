"""
utils/config.py
사용자 설정을 QSettings로 영속화한다.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any


class AppConfig:
    """앱 전반 설정 관리자."""

    APP_NAME = "translatepdf_v2"
    ORG_NAME = "JAGC-AI"

    def __init__(self) -> None:
        from PySide6.QtCore import QSettings  # type: ignore
        self._settings = QSettings(self.ORG_NAME, self.APP_NAME)

    def get(self, key: str, default: Any = None) -> Any:
        return self._settings.value(key, default)

    def set(self, key: str, value: Any) -> None:
        self._settings.setValue(key, value)

    def save(self) -> None:
        self._settings.sync()

    # --- 편의 프로퍼티 ---

    @property
    def output_dir(self) -> Path:
        path = self.get("output_dir", str(Path.home() / "Documents" / "translatepdf_v2"))
        return Path(path)

    @output_dir.setter
    def output_dir(self, value: Path) -> None:
        self.set("output_dir", str(value))

    @property
    def translator_engine(self) -> str:
        return str(self.get("translator_engine", "opus"))

    @translator_engine.setter
    def translator_engine(self, value: str) -> None:
        self.set("translator_engine", value)

    @property
    def output_format_hwpx(self) -> bool:
        return self.get("output_format_hwpx", True) in (True, "true")

    @output_format_hwpx.setter
    def output_format_hwpx(self, v: bool) -> None:
        self.set("output_format_hwpx", v)

    @property
    def output_format_docx(self) -> bool:
        return self.get("output_format_docx", True) in (True, "true")

    @output_format_docx.setter
    def output_format_docx(self, v: bool) -> None:
        self.set("output_format_docx", v)

    @property
    def output_format_pdf(self) -> bool:
        return self.get("output_format_pdf", True) in (True, "true")

    @output_format_pdf.setter
    def output_format_pdf(self, v: bool) -> None:
        self.set("output_format_pdf", v)

    @property
    def translation_mode(self) -> str:
        """'korean_only' or 'bilingual'"""
        return str(self.get("translation_mode", "korean_only"))

    @translation_mode.setter
    def translation_mode(self, v: str) -> None:
        self.set("translation_mode", v)

    @property
    def ocr_dpi(self) -> int:
        return int(self.get("ocr_dpi", 200))

    @ocr_dpi.setter
    def ocr_dpi(self, v: int) -> None:
        self.set("ocr_dpi", v)

    @property
    def use_table_recognition(self) -> bool:
        return self.get("use_table_recognition", True) in (True, "true")

    @use_table_recognition.setter
    def use_table_recognition(self, v: bool) -> None:
        self.set("use_table_recognition", v)

    @property
    def quality_mode(self) -> str:
        """'fast' or 'accurate'"""
        return str(self.get("quality_mode", "fast"))

    @quality_mode.setter
    def quality_mode(self, v: str) -> None:
        self.set("quality_mode", v)

    @property
    def recent_files(self) -> list[str]:
        val = self.get("recent_files", [])
        if isinstance(val, str):
            return [val] if val else []
        return list(val) if val else []

    def add_recent_file(self, path: str) -> None:
        files = self.recent_files
        if path in files:
            files.remove(path)
        files.insert(0, path)
        self.set("recent_files", files[:10])
