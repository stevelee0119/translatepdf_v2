"""웹 변환에서 PDF 출력을 선택하면 번역본 PDF가 만들어지는지 확인한다."""
from pathlib import Path

import web_processor
from web_processor import TaskState, WebProcessOptions

SAMPLE = Path(__file__).parent / "fixtures" / "sample.pdf"


class FakeTranslator:
    def translate(self, text):
        return "번역: " + text

    def translate_batch(self, texts, progress_callback=None):
        return [self.translate(text) for text in texts]


def test_pdf_output_creates_original_and_translated_pdf(tmp_path, monkeypatch):
    monkeypatch.setattr(web_processor, "_get_translator", lambda engine: FakeTranslator())
    options = WebProcessOptions(
        pdf_path=SAMPLE, output_dir=tmp_path, output_docx=False, output_hwpx=False, output_pdf=True,
    )
    state = TaskState()

    web_processor._run_pipeline(options, state)

    assert state.result.success, state.result.error_message
    assert sorted(f.name for f in state.result.output_files) == ["sample_번역.pdf", "sample_원문.pdf"]
