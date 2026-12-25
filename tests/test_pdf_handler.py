"""PDF 페이지 순회 시 불필요한 렌더링을 하지 않는지 확인한다."""
from core.pdf_handler import PDFHandler


def make_text_pdf(path):
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument.new()
    pdf.new_page(200, 200)
    pdf.save(str(path))


def test_text_pages_are_not_rendered(tmp_path, monkeypatch):
    path = tmp_path / "a.pdf"
    make_text_pdf(path)
    rendered = []

    with PDFHandler(path) as handler:
        monkeypatch.setattr(handler, "page_has_text_layer", lambda idx: True)
        monkeypatch.setattr(handler, "render_page", lambda idx, dpi=200: rendered.append(idx))
        pages = list(handler.iter_pages())

    assert pages == [(0, True, None)]
    assert rendered == []


def test_image_pages_are_rendered(tmp_path):
    path = tmp_path / "a.pdf"
    make_text_pdf(path)

    with PDFHandler(path) as handler:
        ((index, has_text, image),) = list(handler.iter_pages(dpi=72))

    assert (index, has_text) == (0, False)
    assert image.size == (200, 200)
