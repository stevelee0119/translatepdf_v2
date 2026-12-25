"""영어가 아닌 글(이미 한국어이거나 숫자·기호뿐인 글)은 번역기에 넘기지 않는다."""
from types import SimpleNamespace

import pytest

from translate.base_translator import needs_translation
from translate.nllb_translator import NLLBTranslator
from translate.opus_translator import OpusMtTranslator


@pytest.mark.parametrize("text, expected", [
    ("The commander is responsible for training.", True),
    ("Year", True),
    ("Autopsy of 180 cases (부검) in Korea", True),
    ("1945년 9월 한반도 남부에 진주한 미군은 의료체계를 도입했다.", False),
    ("주둔지병원(station hospital)은 고정형 병원이다.", False),
    ("1955 [17]", False),
    ("2001;46:782-3.", False),
    ("", False),
])
def test_needs_translation(text, expected):
    assert needs_translation(text) is expected


def exploding_model():
    def fail(*args, **kwargs):
        raise AssertionError("번역 모델이 호출되면 안 된다")
    return SimpleNamespace(translate_batch=fail, generate=fail)


@pytest.mark.parametrize("translator_class", [OpusMtTranslator, NLLBTranslator])
@pytest.mark.parametrize("text", ["4. 재판권과 검시의 법적 틀", "1955 [17]"])
def test_translators_return_non_english_text_unchanged(translator_class, text):
    translator = translator_class()
    translator._model = exploding_model()
    translator.load_model = lambda: None

    assert translator.translate(text) == text
