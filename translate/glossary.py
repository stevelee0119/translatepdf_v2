"""
translate/glossary.py
영-한 용어집 로딩·적용·저장 모듈.
번역 전 영어 원문에 플레이스홀더를 삽입하고, 번역 후 한국어 용어로 복원한다.
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

DEFAULT_GLOSSARY_PATH = Path.home() / ".translatepdf_v2" / "glossary.json"


class Glossary:
    """영-한 전문 용어집 관리 클래스."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self._path = path or DEFAULT_GLOSSARY_PATH
        self._terms: dict[str, str] = {}   # 영어 원문 → 한국어 번역

    # ------------------------------------------------------------------
    # 영속성
    # ------------------------------------------------------------------

    def load(self) -> None:
        if self._path.exists():
            with open(self._path, encoding="utf-8") as f:
                data = json.load(f)
            self._terms = {str(k): str(v) for k, v in data.items()}
            logger.info(f"용어집 로드: {len(self._terms)}개 항목")

    def save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._path, "w", encoding="utf-8") as f:
            json.dump(self._terms, f, ensure_ascii=False, indent=2)

    def import_csv(self, csv_path: Path) -> int:
        """CSV (영어,한국어 형식) 파일에서 용어를 가져온다. 추가된 항목 수 반환."""
        import csv
        count = 0
        with open(csv_path, encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) >= 2:
                    en, ko = row[0].strip(), row[1].strip()
                    if en and ko:
                        self._terms[en] = ko
                        count += 1
        return count

    def export_csv(self, csv_path: Path) -> None:
        import csv
        with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["영어", "한국어"])
            for en, ko in sorted(self._terms.items()):
                writer.writerow([en, ko])

    # ------------------------------------------------------------------
    # 용어 관리
    # ------------------------------------------------------------------

    def add(self, en_term: str, ko_term: str) -> None:
        self._terms[en_term.strip()] = ko_term.strip()

    def remove(self, en_term: str) -> None:
        self._terms.pop(en_term.strip(), None)

    def items(self) -> list[tuple[str, str]]:
        return sorted(self._terms.items())

    def __len__(self) -> int:
        return len(self._terms)

    # ------------------------------------------------------------------
    # 번역 파이프라인 적용
    # ------------------------------------------------------------------

    def apply_to_translation(self, translated_text: str, original_text: str) -> str:
        """
        번역 결과에 용어집을 사후 적용한다.
        원문에서 발견된 영어 용어가 번역 결과에 영어 그대로 남아 있으면 한국어로 치환한다.
        """
        if not self._terms:
            return translated_text

        result = translated_text
        # 긴 용어 우선 적용 (부분 매칭 방지)
        sorted_terms = sorted(self._terms.items(), key=lambda x: -len(x[0]))
        for en, ko in sorted_terms:
            # 대소문자 무시, 단어 경계 매칭
            pattern = re.compile(re.escape(en), re.IGNORECASE)
            result = pattern.sub(ko, result)
        return result

    def preprocess(self, text: str) -> tuple[str, dict[str, str]]:
        """
        번역 전: 용어집 항목을 고유 플레이스홀더로 치환.
        반환: (치환된 텍스트, 플레이스홀더→한국어 매핑)
        """
        placeholder_map: dict[str, str] = {}
        result = text
        sorted_terms = sorted(self._terms.items(), key=lambda x: -len(x[0]))
        for idx, (en, ko) in enumerate(sorted_terms):
            placeholder = f"[[TERM{idx:04d}]]"
            pattern = re.compile(re.escape(en), re.IGNORECASE)
            if pattern.search(result):
                result = pattern.sub(placeholder, result)
                placeholder_map[placeholder] = ko
        return result, placeholder_map

    def postprocess(self, translated: str, placeholder_map: dict[str, str]) -> str:
        """번역 후: 플레이스홀더를 한국어 용어로 복원."""
        result = translated
        for placeholder, ko in placeholder_map.items():
            result = result.replace(placeholder, ko)
        return result
