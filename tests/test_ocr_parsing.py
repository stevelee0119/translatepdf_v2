"""PP-StructureV3 (paddleocr 3.x) 결과 해석 회귀 테스트."""
from types import SimpleNamespace

from PIL import Image

from core.document_model import HeadingLevel, ImageBlock, Paragraph, Table
from ocr.paddle_ocr import PaddleOCREngine


def block(label, content="", bbox=(0, 0, 40, 40)):
    return SimpleNamespace(label=label, content=content, bbox=list(bbox))


def run(blocks):
    engine = PaddleOCREngine()
    engine._pipeline = SimpleNamespace(predict=lambda _img: [{"parsing_res_list": blocks}])
    return engine.process_image(Image.new("RGB", (100, 100)), page_index=2)


def test_titles_and_text_are_extracted_in_order():
    elements = run([
        block("doc_title", "Manual "), block("paragraph_title", "Chapter 1"), block("text", "Body"),
    ])

    assert [(type(e), e.text, e.heading_level, e.page_index) for e in elements] == [
        (Paragraph, "Manual", HeadingLevel.H1, 2),
        (Paragraph, "Chapter 1", HeadingLevel.H2, 2),
        (Paragraph, "Body", HeadingLevel.BODY, 2),
    ]


def test_table_html_becomes_table():
    html = "<table><tr><td>Name</td><td>Rank</td></tr></table>"

    (table,) = run([block("table", html)])

    assert isinstance(table, Table)
    assert [[c.text for c in row] for row in table.cells] == [["Name", "Rank"]]


def test_image_block_is_cropped_from_page():
    (image,) = run([block("image", bbox=(10, 20, 60, 50))])

    assert isinstance(image, ImageBlock)
    assert image.image.size == (50, 30)
