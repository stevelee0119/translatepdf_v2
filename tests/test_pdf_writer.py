"""PDF 저장 테스트 — 실제로 저장한 PDF에서 글자를 다시 읽어 확인한다."""
import pdfplumber
import pytest
from PIL import Image

from core.document_model import CellData, Document, HeadingLevel, ImageBlock, Paragraph, Table
from export import pdf_writer
from export.pdf_writer import PdfWriter


@pytest.fixture
def document():
    doc = Document()
    doc.add(Paragraph(text="Chapter One", translated_text="제1장", page_index=0,
                      heading_level=HeadingLevel.H1))
    doc.add(Paragraph(text="Read <all> warnings & notes.", translated_text="모든 <경고>와 주의 & 참고를 읽으십시오.",
                      page_index=0))
    doc.add(Table(
        rows=1, cols=2, page_index=0,
        cells=[[
            CellData(text="Name", translated_text="이름"),
            CellData(text="Rank", translated_text="계급"),
        ]],
    ))
    doc.add(ImageBlock(image=Image.new("RGB", (40, 20), "red"), page_index=0))
    doc.add(Paragraph(text="Second page", translated_text="둘째 쪽", page_index=1))
    return doc


def pages_text(path):
    with pdfplumber.open(str(path)) as pdf:
        return [(page.extract_text() or "") for page in pdf.pages]


@pytest.mark.parametrize("method, expected", [
    ("write_original", ["Chapter One", "Read <all> warnings & notes.", "Name", "Rank", "Second page"]),
    ("write_translated", ["제1장", "모든 <경고>와 주의 & 참고를 읽으십시오.", "이름", "계급", "둘째 쪽"]),
])
def test_writer_saves_text_table_and_image(document, tmp_path, method, expected):
    output = tmp_path / "결과_번역.pdf"

    warnings = getattr(PdfWriter(), method)(document, output)

    # 한글 글꼴 파일이 없는 컴퓨터(예: CI 서버)에서는 내장하지 못했다는 경고 한 건이 나온다.
    font_installed = any(regular.exists() for regular, _bold in pdf_writer.FONT_CANDIDATES)
    assert warnings == ([] if font_installed else [pdf_writer.FALLBACK_WARNING])
    text = "\n".join(pages_text(output))
    assert [item for item in expected if item not in text] == []
    with pdfplumber.open(str(output)) as pdf:
        assert len(pdf.pages[0].images) == 1


def test_bilingual_puts_translation_on_the_page_after_the_original(document, tmp_path):
    output = tmp_path / "결과_영한병기.pdf"

    PdfWriter().write_bilingual(document, output)

    pages = pages_text(output)
    assert len(pages) == 4
    assert "Chapter One" in pages[0] and "제1장" in pages[1]
    assert "Second page" in pages[2] and "둘째 쪽" in pages[3]


def test_missing_korean_font_falls_back_and_warns(document, tmp_path, monkeypatch):
    """한글 글꼴 파일이 없는 서버에서도 저장은 되고, 그 사실을 경고로 알린다."""
    monkeypatch.setattr(pdf_writer, "FONT_CANDIDATES", [])
    output = tmp_path / "결과_번역.pdf"

    warnings = PdfWriter().write_translated(document, output)

    assert len(warnings) == 1 and "글꼴" in warnings[0]
    assert "제1장" in "\n".join(pages_text(output))
