
import pytest

from backend.tts.xtts_engine import (
    _clean_text_for_xtts,
    _ends_sentence,
    _prepare_synth_text,
    _split_text,
    apply_pronunciation_overrides,
)
from backend.tts.edge_tts_engine import extract_paragraph_texts


# --- _clean_text_for_xtts ---


def test_clean_text_strips_nbsp():
    assert _clean_text_for_xtts("hello\xa0world") == "hello world"


def test_clean_text_normalises_whitespace():
    assert _clean_text_for_xtts("hello   world") == "hello world"


def test_clean_text_strips_leading_trailing():
    assert _clean_text_for_xtts("  hello  ") == "hello"


def test_clean_text_combined():
    assert _clean_text_for_xtts("  foo\xa0\xa0bar   baz  ") == "foo bar baz"


# --- _split_text ---


def test_split_text_short_returns_single():
    text = "This is a short sentence."
    result = _split_text(text)
    assert result == [text]


def test_split_text_long_splits_at_sentences():
    text = "First sentence is here and it goes on a while. Second sentence follows with even more words added. Third sentence comes along and keeps going further. Fourth sentence rounds it out nicely."
    assert len(text) > 150
    result = _split_text(text)
    assert len(result) > 1


def test_split_text_oversized_splits_at_comma():
    text = "This is a very long single sentence clause that keeps going and going without any period, and then it continues with many more words after the comma to significantly exceed the character limit that is set for each individual chunk"
    assert len(text) > 150
    result = _split_text(text)
    assert len(result) >= 2


# --- _ends_sentence ---


def test_ends_sentence_period():
    assert _ends_sentence("Hello.") is True


def test_ends_sentence_semicolon():
    assert _ends_sentence("Hello;") is True


def test_ends_sentence_exclamation():
    assert _ends_sentence("Hello!") is True


def test_ends_sentence_question():
    assert _ends_sentence("Hello?") is True


def test_ends_sentence_period_with_quote():
    assert _ends_sentence('He said "hello."') is True


def test_ends_sentence_no_punctuation():
    assert _ends_sentence("Hello") is False


def test_ends_sentence_comma():
    assert _ends_sentence("Hello,") is False


def test_ends_sentence_trailing_whitespace():
    assert _ends_sentence("Hello.  ") is True


# --- _prepare_synth_text ---


def test_prepare_synth_replaces_period_with_semicolon():
    result = _prepare_synth_text("Hello. World.")
    assert ". " not in result
    assert "; " in result or result.endswith(";")


def test_prepare_synth_adds_padding():
    result = _prepare_synth_text("Hello world")
    assert result.endswith("...")


def test_prepare_synth_no_padding_if_ends_punctuation():
    result = _prepare_synth_text("Hello world!")
    assert not result.endswith("...")


# --- apply_pronunciation_overrides ---


def test_apply_overrides_basic():
    overrides = [("Kara", "KAH-rah", False)]
    result = apply_pronunciation_overrides("Kara walked away.", overrides)
    assert "KAH-rah" in result
    assert "Kara" not in result


def test_apply_overrides_case_insensitive():
    overrides = [("kara", "KAH-rah", False)]
    result = apply_pronunciation_overrides("KARA walked away.", overrides)
    assert "KAH-rah" in result


def test_apply_overrides_case_sensitive():
    overrides = [("Kara", "KAH-rah", True)]
    result = apply_pronunciation_overrides("kara walked away.", overrides)
    assert "KAH-rah" not in result
    assert "kara" in result


def test_apply_overrides_word_boundary():
    overrides = [("car", "vehicle", False)]
    result = apply_pronunciation_overrides("The scar was visible.", overrides)
    assert "scar" in result


def test_apply_overrides_empty_list():
    result = apply_pronunciation_overrides("Hello world.", [])
    assert result == "Hello world."


# --- extract_paragraph_texts ---


def test_extract_paragraphs_basic():
    html = "<p>First paragraph.</p><p>Second paragraph.</p>"
    result = extract_paragraph_texts(html)
    assert result == ["First paragraph.", "Second paragraph."]


def test_extract_paragraphs_skips_empty():
    html = "<p>Content.</p><p></p><p>More content.</p>"
    result = extract_paragraph_texts(html)
    assert result == ["Content.", "More content."]


def test_extract_paragraphs_strips_tags():
    html = "<p>Hello <em>world</em>.</p>"
    result = extract_paragraph_texts(html)
    assert len(result) == 1
    assert "Hello" in result[0]
    assert "world" in result[0]
    assert "<em>" not in result[0]


def test_extract_paragraphs_empty_html():
    result = extract_paragraph_texts("")
    assert result == []
