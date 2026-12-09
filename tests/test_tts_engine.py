import os
import struct

import pytest

from backend.tts.edge_tts_engine import (
    SEPARATOR_PATTERN,
    _generate_silent_mp3,
    extract_paragraph_texts,
    is_separator,
)


# --- is_separator ---


def test_is_separator_asterisks():
    assert is_separator("***") is True


def test_is_separator_dashes():
    assert is_separator("---") is True


def test_is_separator_tildes():
    assert is_separator("~~~") is True


def test_is_separator_em_dash():
    assert is_separator("—") is True


def test_is_separator_en_dash():
    assert is_separator("–") is True


def test_is_separator_equals():
    assert is_separator("===") is True


def test_is_separator_dots():
    assert is_separator("...") is True


def test_is_separator_bullet():
    assert is_separator("•") is True


def test_is_separator_middle_dot():
    assert is_separator("·") is True


def test_is_separator_hash():
    assert is_separator("###") is True


def test_is_separator_plus():
    assert is_separator("+++") is True


def test_is_separator_underscore():
    assert is_separator("___") is True


def test_is_separator_with_surrounding_whitespace():
    assert is_separator("  ***  ") is True


def test_is_separator_single_char():
    assert is_separator("*") is True


def test_is_separator_max_length():
    assert is_separator("----------") is True


def test_is_separator_too_long_returns_false():
    assert is_separator("-----------") is False


def test_is_separator_normal_sentence():
    assert is_separator("Hello world") is False


def test_is_separator_empty_string():
    assert is_separator("") is False


def test_is_separator_only_spaces():
    assert is_separator("   ") is False


def test_is_separator_mixed_allowed_chars():
    assert is_separator("*~*") is True


def test_is_separator_alphanumeric():
    assert is_separator("abc") is False


def test_is_separator_scene_break_label():
    assert is_separator("Scene break") is False


# --- extract_paragraph_texts ---


def test_extract_paragraph_texts_simple():
    html = "<p>Hello world</p>"
    result = extract_paragraph_texts(html)
    assert result == ["Hello world"]


def test_extract_paragraph_texts_multiple():
    html = "<p>First</p><p>Second</p><p>Third</p>"
    result = extract_paragraph_texts(html)
    assert result == ["First", "Second", "Third"]


def test_extract_paragraph_texts_skips_empty():
    html = "<p>Real paragraph</p><p>  </p><p></p><p>Another</p>"
    result = extract_paragraph_texts(html)
    assert result == ["Real paragraph", "Another"]


def test_extract_paragraph_texts_strips_tags():
    html = "<p><em>Italic</em> and <strong>bold</strong> text</p>"
    result = extract_paragraph_texts(html)
    assert len(result) == 1
    assert "Italic" in result[0]
    assert "bold" in result[0]
    assert "text" in result[0]


def test_extract_paragraph_texts_no_paragraphs():
    html = "<div>No paragraphs here</div>"
    result = extract_paragraph_texts(html)
    assert result == []


def test_extract_paragraph_texts_ignores_non_p_elements():
    html = "<h1>Title</h1><p>Body</p><span>Extra</span>"
    result = extract_paragraph_texts(html)
    assert result == ["Body"]


def test_extract_paragraph_texts_nested_p_in_div():
    html = "<div><p>Inside div</p></div><p>Outside div</p>"
    result = extract_paragraph_texts(html)
    assert result == ["Inside div", "Outside div"]


def test_extract_paragraph_texts_empty_html():
    result = extract_paragraph_texts("")
    assert result == []


def test_extract_paragraph_texts_separator_included():
    html = "<p>First paragraph</p><p>***</p><p>Second paragraph</p>"
    result = extract_paragraph_texts(html)
    assert result == ["First paragraph", "***", "Second paragraph"]


def test_extract_paragraph_texts_whitespace_stripped():
    html = "<p>  Leading and trailing  </p>"
    result = extract_paragraph_texts(html)
    assert result == ["Leading and trailing"]


# --- _generate_silent_mp3 ---


def test_generate_silent_mp3_creates_file(tmp_path):
    path = str(tmp_path / "silence.mp3")
    _generate_silent_mp3(path)
    assert os.path.exists(path)


def test_generate_silent_mp3_nonzero_size(tmp_path):
    path = str(tmp_path / "silence.mp3")
    _generate_silent_mp3(path)
    assert os.path.getsize(path) > 0


def test_generate_silent_mp3_starts_with_sync_word(tmp_path):
    path = str(tmp_path / "silence.mp3")
    _generate_silent_mp3(path)
    with open(path, "rb") as f:
        header = f.read(2)
    assert header[0] == 0xFF
    assert (header[1] & 0xE0) == 0xE0


def test_generate_silent_mp3_frame_count_matches_duration(tmp_path):
    path = str(tmp_path / "silence.mp3")
    duration = 1.0
    _generate_silent_mp3(path, duration_seconds=duration)
    expected_frames = int(duration / 0.026)
    frame_size = 4 + 413
    expected_bytes = expected_frames * frame_size
    assert os.path.getsize(path) == expected_bytes


def test_generate_silent_mp3_longer_duration_is_larger(tmp_path):
    short_path = str(tmp_path / "short.mp3")
    long_path = str(tmp_path / "long.mp3")
    _generate_silent_mp3(short_path, duration_seconds=1.0)
    _generate_silent_mp3(long_path, duration_seconds=5.0)
    assert os.path.getsize(long_path) > os.path.getsize(short_path)


def test_generate_silent_mp3_default_duration(tmp_path):
    path = str(tmp_path / "default.mp3")
    _generate_silent_mp3(path)
    expected_frames = int(2.5 / 0.026)
    frame_size = 4 + 413
    expected_bytes = expected_frames * frame_size
    assert os.path.getsize(path) == expected_bytes


def test_generate_silent_mp3_overwrites_existing(tmp_path):
    path = str(tmp_path / "silence.mp3")
    with open(path, "wb") as f:
        f.write(b"old data")
    _generate_silent_mp3(path, duration_seconds=1.0)
    with open(path, "rb") as f:
        data = f.read(4)
    assert data == bytes([0xFF, 0xFB, 0x90, 0x00])
