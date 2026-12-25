"""hwpx 저장 회귀 테스트 — 실제 python-hwpx로 저장하고 본문 XML을 확인한다."""
import zipfile

import pytest

from core.document_model import CellData, Document, Paragraph, Table
from export.hwpx_writer import HwpxWriter


@pytest.fixture
def document():
    doc = Document()
    doc.add(Paragraph(text="Hello", translated_text="안녕하세요", page_index=0))
    doc.add(Table(
        rows=1, cols=2, page_index=0,
        cells=[[
            CellData(text="Name", translated_text="이름"),
            CellData(text="Rank", translated_text="계급"),
        ]],
    ))
    return doc


def body_xml(path):
    with zipfile.ZipFile(path) as archive:
        return "".join(
            archive.read(name).decode("utf-8")
            for name in archive.namelist() if "section" in name and name.endswith(".xml")
        )


@pytest.mark.parametrize("method, expected", [
    ("write_original", ["Hello", "Name", "Rank"]),
    ("write_translated", ["안녕하세요", "이름", "계급"]),
    ("write_bilingual", ["Hello", "Name", "Rank", "안녕하세요", "이름", "계급"]),
])
def test_writer_saves_text_and_table(document, tmp_path, method, expected):
    output = tmp_path / "결과_번역.hwpx"

    warnings = getattr(HwpxWriter(), method)(document, output)

    assert warnings == []
    xml = body_xml(output)
    assert "<hp:tbl" in xml
    assert [text for text in expected if text not in xml] == []
