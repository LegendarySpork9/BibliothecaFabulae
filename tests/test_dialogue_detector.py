import asyncio

import pytest

from backend.tts.dialogue_detector import (
    HeuristicDetector,
    ParagraphAttribution,
    _detect_pronoun_gender,
    _extract_speaker_from_tag,
    _gender_from_pronouns,
    _has_dialogue,
    _match_speaker_to_character,
    _segment_type_from_gender,
    get_detector,
)


# --- _has_dialogue ---


def test_has_dialogue_straight_quotes():
    assert _has_dialogue('He said, "Hello there."') is True


def test_has_dialogue_curly_quotes():
    assert _has_dialogue('He said, “Hello there.”') is True


def test_has_dialogue_curly_single_quotes():
    assert _has_dialogue("He said, ‘Hello there.’") is True


def test_has_dialogue_no_quotes():
    assert _has_dialogue("The sun set behind the mountains.") is False


def test_has_dialogue_single_quote_mark():
    assert _has_dialogue('She said "hello') is False


def test_has_dialogue_empty():
    assert _has_dialogue("") is False


# --- _segment_type_from_gender ---


def test_segment_type_male():
    assert _segment_type_from_gender("Male") == "male_dialogue"


def test_segment_type_female():
    assert _segment_type_from_gender("Female") == "female_dialogue"


def test_segment_type_m():
    assert _segment_type_from_gender("m") == "male_dialogue"


def test_segment_type_f():
    assert _segment_type_from_gender("f") == "female_dialogue"


def test_segment_type_none():
    assert _segment_type_from_gender(None) == "unknown_dialogue"


def test_segment_type_nonbinary():
    assert _segment_type_from_gender("Non-binary") == "unknown_dialogue"


# --- _gender_from_pronouns ---


def test_gender_from_pronouns_male():
    assert _gender_from_pronouns(10, 2, 1) == "Male"


def test_gender_from_pronouns_female():
    assert _gender_from_pronouns(2, 10, 1) == "Female"


def test_gender_from_pronouns_tie():
    assert _gender_from_pronouns(5, 5, 0) is None


def test_gender_from_pronouns_zero():
    assert _gender_from_pronouns(0, 0, 0) is None


# --- _match_speaker_to_character ---


CHARS = [
    {"id": 1, "name": "Clark Kent", "gender": "Male"},
    {"id": 2, "name": "Kara Danvers", "gender": "Female"},
    {"id": 3, "name": "Martha Kent", "gender": "Female"},
]


def test_match_exact():
    result = _match_speaker_to_character("Clark Kent", CHARS)
    assert result is not None
    assert result["id"] == 1


def test_match_first_name():
    result = _match_speaker_to_character("Kara", CHARS)
    assert result is not None
    assert result["id"] == 2


def test_match_last_name():
    result = _match_speaker_to_character("Kent", CHARS)
    assert result is not None
    assert result["id"] == 1


def test_match_case_insensitive():
    result = _match_speaker_to_character("clark kent", CHARS)
    assert result is not None
    assert result["id"] == 1


def test_match_no_match():
    result = _match_speaker_to_character("Bruce Wayne", CHARS)
    assert result is None


def test_match_empty_name():
    result = _match_speaker_to_character("", CHARS)
    assert result is None


def test_match_empty_characters():
    result = _match_speaker_to_character("Clark Kent", [])
    assert result is None


# --- _extract_speaker_from_tag ---


def test_extract_speaker_said():
    result = _extract_speaker_from_tag('"Hello," said Clark.', CHARS)
    assert result == "Clark Kent"


def test_extract_speaker_asked():
    result = _extract_speaker_from_tag('"Really?" asked Kara.', CHARS)
    assert result == "Kara Danvers"


def test_extract_speaker_before_verb():
    result = _extract_speaker_from_tag('Martha whispered, "Be careful."', CHARS)
    assert result == "Martha Kent"


def test_extract_speaker_no_verb():
    result = _extract_speaker_from_tag('"Hello there."', CHARS)
    assert result is None


def test_extract_speaker_no_match():
    result = _extract_speaker_from_tag('"Hello," said Bruce.', CHARS)
    assert result is None


# --- _detect_pronoun_gender ---


def test_pronoun_she_said():
    assert _detect_pronoun_gender('She said, "Leave him alone."') == "Female"


def test_pronoun_he_replied():
    assert _detect_pronoun_gender('He replied, "I will."') == "Male"


def test_pronoun_no_verb():
    assert _detect_pronoun_gender("She walked away.") is None


def test_pronoun_no_pronoun():
    assert _detect_pronoun_gender('Clark said, "Hello."') is None


def test_pronoun_her_whispered():
    assert _detect_pronoun_gender('She whispered, "Be careful."') == "Female"


# --- HeuristicDetector ---


@pytest.mark.asyncio
async def test_heuristic_empty():
    detector = HeuristicDetector()
    result = await detector.detect([], [])
    assert result == []


@pytest.mark.asyncio
async def test_heuristic_narration_only():
    detector = HeuristicDetector()
    paragraphs = [
        "The sun set behind the mountains.",
        "It was a quiet evening.",
    ]
    result = await detector.detect(paragraphs, [])
    assert len(result) == 2
    assert all(r.segment_type == "narration" for r in result)


@pytest.mark.asyncio
async def test_heuristic_detects_dialogue():
    detector = HeuristicDetector()
    paragraphs = [
        '"Hello," said Clark. "How are you?"',
        "The room was silent.",
    ]
    result = await detector.detect(paragraphs, CHARS)
    assert result[0].segment_type == "male_dialogue"
    assert result[0].speaker_name == "Clark Kent"
    assert result[1].segment_type == "narration"


@pytest.mark.asyncio
async def test_heuristic_female_dialogue():
    detector = HeuristicDetector()
    paragraphs = [
        'Martha replied, "That sounds wonderful."',
    ]
    result = await detector.detect(paragraphs, CHARS)
    assert result[0].segment_type == "female_dialogue"
    assert result[0].speaker_name == "Martha Kent"


@pytest.mark.asyncio
async def test_heuristic_pronoun_fallback():
    detector = HeuristicDetector()
    paragraphs = [
        'She added, "Leave him alone."',
    ]
    result = await detector.detect(paragraphs, [])
    assert result[0].segment_type == "female_dialogue"


@pytest.mark.asyncio
async def test_heuristic_unknown_dialogue():
    detector = HeuristicDetector()
    paragraphs = [
        '"What is going on?"',
    ]
    result = await detector.detect(paragraphs, [])
    assert result[0].segment_type == "unknown_dialogue"


@pytest.mark.asyncio
async def test_heuristic_mixed_chapter():
    detector = HeuristicDetector()
    paragraphs = [
        "The day began like any other.",
        'Clark said, "Good morning."',
        '"Good morning," Martha replied.',
        "They sat down for breakfast.",
        '"Be careful today," Martha whispered.',
    ]
    result = await detector.detect(paragraphs, CHARS)
    assert result[0].segment_type == "narration"
    assert result[1].segment_type == "male_dialogue"
    assert result[2].segment_type == "female_dialogue"
    assert result[3].segment_type == "narration"
    assert result[4].segment_type == "female_dialogue"


# --- get_detector ---


def test_get_detector_returns_detector():
    detector = get_detector()
    assert hasattr(detector, "detect")
