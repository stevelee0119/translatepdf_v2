"""웹 서버의 번역 모델 재사용 회귀 테스트."""
import web_processor
from web_processor import WebProcessOptions


def test_translator_is_loaded_once_and_reused(tmp_path, monkeypatch):
    loads = []

    class Translator:
        def load_model(self):
            loads.append(1)

    monkeypatch.setattr(web_processor, "OpusMtTranslator", Translator)
    monkeypatch.setattr(web_processor, "_translators", {})
    options = WebProcessOptions(pdf_path=tmp_path / "a.pdf", output_dir=tmp_path)

    first = web_processor._get_translator(options.translator_engine)
    second = web_processor._get_translator(options.translator_engine)

    assert first is second
    assert loads == [1]
