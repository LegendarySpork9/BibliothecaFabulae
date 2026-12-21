import sys
import types
from unittest.mock import MagicMock

import pytest

_sf_stub = types.ModuleType("soundfile")
_torch_stub = MagicMock()
_torch_stub.cuda.is_available.return_value = False

sys.modules.setdefault("soundfile", _sf_stub)
sys.modules.setdefault("torch", _torch_stub)

from gpu_worker.tts_engine import (  # noqa: E402
    _clean_text_for_xtts,
    _ends_sentence,
    _prepare_synth_text,
    _split_text,
    _trim_silence,
)


# --- _clean_text_for_xtts ---


def test_clean_text_normalises_whitespace():
    assert _clean_text_for_xtts("hello   world") == "hello world"


def test_clean_text_replaces_nbsp():
    assert _clean_text_for_xtts("hello\xa0world") == "hello world"


def test_clean_text_strips_edges():
    assert _clean_text_for_xtts("  hello  ") == "hello"


def test_clean_text_mixed():
    assert _clean_text_for_xtts("  one\xa0\xa0two   three  ") == "one two three"


def test_clean_text_already_clean():
    assert _clean_text_for_xtts("already clean") == "already clean"


# --- _split_text ---


def test_split_text_single_chunk_for_short():
    result = _split_text("Hello world.")
    assert result == ["Hello world."]


def test_split_text_returns_single_for_boundary():
    text = "a" * 150
    result = _split_text(text)
    assert result == [text]


def test_split_text_empty_string():
    result = _split_text("")
    assert result == [""]


def test_split_text_preserves_content():
    text = "Hello. World."
    result = _split_text(text)
    assert result == [text]


# --- _ends_sentence ---


def test_ends_sentence_period():
    assert _ends_sentence("Hello.") is True


def test_ends_sentence_exclamation():
    assert _ends_sentence("Hello!") is True


def test_ends_sentence_question():
    assert _ends_sentence("Hello?") is True


def test_ends_sentence_semicolon():
    assert _ends_sentence("Hello;") is True


def test_ends_sentence_period_quote():
    assert _ends_sentence('He said "Hello."') is True


def test_ends_sentence_question_single_quote():
    assert _ends_sentence("Really?'") is True


def test_ends_sentence_no_punctuation():
    assert _ends_sentence("Hello") is False


def test_ends_sentence_comma():
    assert _ends_sentence("Hello,") is False


def test_ends_sentence_trailing_space():
    assert _ends_sentence("Hello.  ") is True


def test_ends_sentence_exclamation_double_quote():
    assert _ends_sentence('Stop!"') is True


# --- _prepare_synth_text ---


def test_prepare_synth_text_period_to_semicolon():
    result = _prepare_synth_text("Hello world.")
    assert ";" in result
    assert "Hello world" in result


def test_prepare_synth_text_mid_sentence_period():
    result = _prepare_synth_text("One. Two.")
    assert result.count(";") >= 1


def test_prepare_synth_text_no_ending_gets_padding():
    result = _prepare_synth_text("Hello world")
    assert result.endswith("...")


def test_prepare_synth_text_question_mark_preserved():
    result = _prepare_synth_text("Really?")
    assert "?" in result


def test_prepare_synth_text_exclamation_preserved():
    result = _prepare_synth_text("Wow!")
    assert "!" in result


# --- _trim_silence ---


pydub = pytest.importorskip("pydub")


def test_trim_silence_shortens_padded_audio():
    from pydub import AudioSegment
    from pydub.generators import Sine

    silence = AudioSegment.silent(duration=500)
    tone = Sine(440).to_audio_segment(duration=1000)
    audio = silence + tone + silence
    result = _trim_silence(audio)
    assert len(result) < len(audio)


def test_trim_silence_all_silence_returns_original():
    from pydub import AudioSegment

    silence = AudioSegment.silent(duration=1000)
    result = _trim_silence(silence)
    assert len(result) == len(silence)


def test_trim_silence_no_silence_unchanged():
    from pydub.generators import Sine

    tone = Sine(440).to_audio_segment(duration=500)
    result = _trim_silence(tone)
    assert abs(len(result) - len(tone)) < 50
