"""opus-mt 토큰 처리와 메모리 보호 회귀 테스트."""
import pytest

import web_processor
from translate.opus_translator import OpusMtTranslator
from utils import memory


class FakeSpm:
    def __init__(self, pieces):
        self.pieces = pieces

    def encode(self, text, out_type=int):
        words = text.split()
        if out_type is str:
            return words
        return [self.pieces.index(word) if word in self.pieces else 0 for word in words]

    def unk_id(self):
        return 0

    def id_to_piece(self, index):
        return self.pieces[index]

    def decode(self, pieces):
        return " ".join(pieces)


class FakeModel:
    def __init__(self, output=("결과",)):
        self.output = list(output)

    def translate_batch(self, batch, **kwargs):
        self.batch = batch
        self.kwargs = kwargs
        return [type("Result", (), {"hypotheses": [self.output]})()]


def make_translator(output=("결과",)):
    translator = OpusMtTranslator()
    translator._model = FakeModel(output)
    translator._source_spm = FakeSpm(["<unk>", "<s>", "</s>", "hello", "world"])
    translator._target_spm = FakeSpm(["<unk>", "<s>", "</s>", "가", "나"])
    return translator


def test_characters_unknown_to_the_model_are_restored_in_the_output():
    """모델이 모르는 글자(예: │)는 '⁇'로 나오므로 원래 글자로 되돌린다."""
    translator = make_translator(output=["가", "⁇", "나"])

    assert translator.translate("hello │ world") == "가 │ 나"


def test_unknown_marks_are_left_alone_when_they_cannot_be_matched():
    translator = make_translator(output=["가", "⁇", "⁇"])

    assert translator.translate("hello │ world") == "가 ⁇ ⁇"


def test_beam_search_is_used_by_default_and_can_be_lowered_for_slow_servers(monkeypatch):
    """탐색 폭 1에서는 짧은 문장에서 같은 말을 반복하는 오역이 나온다."""
    translator = make_translator()
    translator.translate("hello world")
    assert translator._model.kwargs["beam_size"] == 4

    monkeypatch.setenv("OPUS_BEAM_SIZE", "1")
    translator = make_translator()
    translator.translate("hello world")
    assert translator._model.kwargs["beam_size"] == 1


def test_source_ids_are_mapped_by_position_not_by_spelling():
    """이 모델의 vocab은 한국어 전용이라, 영어 조각은 철자가 아닌 번호로 넘겨야 한다."""
    translator = make_translator()

    assert translator.translate("world hello") == "결과"
    assert translator._model.batch == [["나", "가", "</s>"]]


def test_conversion_is_refused_when_memory_is_too_small(tmp_path, monkeypatch):
    monkeypatch.setenv("OPUS_MODEL_DIR", str(tmp_path / "missing"))
    monkeypatch.setattr(memory, "memory_limit_mb", lambda: 512)

    with pytest.raises(RuntimeError, match="translate.opus_model"):
        OpusMtTranslator().load_model()


def test_nllb_is_refused_when_memory_is_too_small(monkeypatch, tmp_path):
    monkeypatch.setattr(memory, "memory_limit_mb", lambda: 512)
    state = web_processor.TaskState()
    options = web_processor.WebProcessOptions(
        pdf_path=tmp_path / "a.pdf", output_dir=tmp_path, translator_engine="nllb")

    web_processor._run_pipeline(options, state)

    assert state.done and not state.result.success
    assert "메모리" in state.result.error_message


@pytest.mark.parametrize("content, expected", [("536870912\n", 512), ("max\n", None),
                                               ("9223372036854771712\n", None)])
def test_memory_limit_is_read_from_cgroup(tmp_path, monkeypatch, content, expected):
    path = tmp_path / "memory.max"
    path.write_text(content)
    monkeypatch.setattr(memory, "CGROUP_LIMIT_FILES", (path,))

    assert memory.memory_limit_mb() == expected


def test_model_manager_reports_converted_opus_model(tmp_path, monkeypatch):
    from utils.model_manager import ModelManager

    monkeypatch.setenv("OPUS_MODEL_DIR", str(tmp_path))
    manager = ModelManager(cache_dir=tmp_path / "cache")
    assert manager.is_downloaded("opus") is False

    for name in ("model.bin", "source.spm", "target.spm"):
        (tmp_path / name).write_bytes(b"")
    assert manager.is_downloaded("opus") is True
