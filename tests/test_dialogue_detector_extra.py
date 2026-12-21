import pytest

from backend.tts.dialogue_detector import (
    BookNLPDetector,
    HeuristicDetector,
    ParagraphAttribution,
    _booknlp_available,
    _detect_pronoun_gender,
    _extract_speaker_from_tag,
    _gender_from_pronouns,
    _has_dialogue,
    _match_speaker_to_character,
    _segment_type_from_gender,
    _speaker_alias_cache,
)


CHARS = [
    {"id": 1, "name": "Clark Kent", "gender": "Male"},
    {"id": 2, "name": "Kara Danvers", "gender": "Female"},
    {"id": 3, "name": "Martha Kent", "gender": "Female"},
    {"id": 4, "name": "Alexander Luthor", "gender": "Male"},
]


# --- _match_speaker_to_character: alias cache ---


def test_match_speaker_alias_cache_hit():
    _speaker_alias_cache.clear()
    _speaker_alias_cache["lex"] = 4

    result = _match_speaker_to_character("Lex", CHARS)

    assert result is not None
    assert result["id"] == 4


def test_match_speaker_alias_cache_none_mapping():
    _speaker_alias_cache.clear()
    _speaker_alias_cache["nobody"] = None

    result = _match_speaker_to_character("Nobody", CHARS)

    assert result is None


def test_match_speaker_alias_cache_id_not_found():
    _speaker_alias_cache.clear()
    _speaker_alias_cache["ghost"] = 999

    result = _match_speaker_to_character("Ghost", CHARS)

    assert result is None


def test_match_speaker_alias_cache_not_checked_for_known():
    _speaker_alias_cache.clear()
    _speaker_alias_cache["clark kent"] = 2

    result = _match_speaker_to_character("Clark Kent", CHARS)

    assert result["id"] == 1


def test_match_speaker_partial_name_contains():
    result = _match_speaker_to_character("Alexander", CHARS)

    assert result is not None
    assert result["id"] == 4


def test_match_speaker_whitespace():
    result = _match_speaker_to_character("  Clark Kent  ", CHARS)

    assert result is not None
    assert result["id"] == 1


# --- _extract_speaker_from_tag: more patterns ---


def test_extract_speaker_exclaimed():
    result = _extract_speaker_from_tag(
        '"No way!" exclaimed Kara.', CHARS
    )
    assert result == "Kara Danvers"


def test_extract_speaker_murmured():
    result = _extract_speaker_from_tag(
        '"I see," murmured Clark.', CHARS
    )
    assert result == "Clark Kent"


def test_extract_speaker_before_said():
    result = _extract_speaker_from_tag(
        'Clark said, "Watch out!"', CHARS
    )
    assert result == "Clark Kent"


def test_extract_speaker_no_characters():
    result = _extract_speaker_from_tag(
        '"Hello," said someone.', []
    )
    assert result is None


# --- _detect_pronoun_gender: edge cases ---


def test_pronoun_him():
    assert _detect_pronoun_gender('Him, he replied, "Fine."') == "Male"


def test_pronoun_no_match_with_verb():
    assert _detect_pronoun_gender('"Hello," said Clark.') is None


def test_pronoun_they_said():
    assert _detect_pronoun_gender('They said, "Let us go."') is None


# --- _has_dialogue: edge cases ---


def test_has_dialogue_guillemets():
    assert _has_dialogue("Il dit, «Bonjour.»") is True


def test_has_dialogue_mixed_quotes():
    assert _has_dialogue('She said, "Hello."') is True


def test_has_dialogue_only_one_smart_quote():
    assert _has_dialogue('She said \u201CHello') is False


# --- _gender_from_pronouns: edge cases ---


def test_gender_from_pronouns_they_dominant():
    assert _gender_from_pronouns(2, 2, 10) is None


def test_gender_from_pronouns_equal_all():
    assert _gender_from_pronouns(5, 5, 5) is None


# --- _segment_type_from_gender: extra values ---


def test_segment_type_unknown_string():
    assert _segment_type_from_gender("Other") == "unknown_dialogue"


def test_segment_type_empty_string():
    assert _segment_type_from_gender("") == "unknown_dialogue"


# --- ParagraphAttribution: dataclass defaults ---


def test_paragraph_attribution_defaults():
    attr = ParagraphAttribution(paragraph_index=0, segment_type="narration")

    assert attr.speaker_name is None
    assert attr.confidence == 0.0


def test_paragraph_attribution_with_values():
    attr = ParagraphAttribution(
        paragraph_index=3,
        segment_type="male_dialogue",
        speaker_name="Clark Kent",
        confidence=0.8,
    )

    assert attr.paragraph_index == 3
    assert attr.speaker_name == "Clark Kent"
    assert attr.confidence == 0.8


# --- _booknlp_available ---


def test_booknlp_available_returns_bool():
    result = _booknlp_available()
    assert isinstance(result, bool)


# --- BookNLPDetector._find_paragraph ---


def test_find_paragraph_hit():
    boundaries = [(0, 50), (52, 100), (102, 150)]

    result = BookNLPDetector._find_paragraph(10, 30, boundaries)

    assert result == 0


def test_find_paragraph_second():
    boundaries = [(0, 50), (52, 100), (102, 150)]

    result = BookNLPDetector._find_paragraph(60, 90, boundaries)

    assert result == 1


def test_find_paragraph_miss():
    boundaries = [(0, 50), (52, 100)]

    result = BookNLPDetector._find_paragraph(200, 250, boundaries)

    assert result is None


def test_find_paragraph_exact_boundary():
    boundaries = [(0, 50), (52, 100)]

    result = BookNLPDetector._find_paragraph(0, 50, boundaries)

    assert result == 0


def test_find_paragraph_empty_boundaries():
    result = BookNLPDetector._find_paragraph(10, 20, [])

    assert result is None


# --- HeuristicDetector: speaker alternation ---


@pytest.mark.asyncio
async def test_heuristic_speaker_alternation():
    detector = HeuristicDetector()
    paragraphs = [
        'Clark said, "Good morning."',
        '"Good morning to you too."',
    ]
    result = await detector.detect(paragraphs, CHARS)

    assert result[0].segment_type == "male_dialogue"
    assert result[0].speaker_name == "Clark Kent"
    assert result[1].speaker_name == "Kara Danvers"
    assert result[1].segment_type == "female_dialogue"


@pytest.mark.asyncio
async def test_heuristic_no_alternation_without_characters():
    detector = HeuristicDetector()
    paragraphs = [
        '"Good morning," said someone unknown.',
        '"Good morning to you too."',
    ]
    result = await detector.detect(paragraphs, [])

    assert result[0].segment_type == "unknown_dialogue"
    assert result[1].segment_type == "unknown_dialogue"


@pytest.mark.asyncio
async def test_heuristic_confidence_values():
    detector = HeuristicDetector()
    paragraphs = [
        "The sun rose.",
        'She said, "Hello."',
        '"Who goes there?"',
    ]
    result = await detector.detect(paragraphs, [])

    assert result[0].confidence == 0.9
    assert result[1].confidence == 0.5
    assert result[2].confidence == 0.3


@pytest.mark.asyncio
async def test_heuristic_named_speaker_confidence():
    detector = HeuristicDetector()
    paragraphs = [
        'Clark said, "Hello."',
    ]
    result = await detector.detect(paragraphs, CHARS)

    assert result[0].confidence == 0.6


@pytest.mark.asyncio
async def test_heuristic_single_paragraph_narration():
    detector = HeuristicDetector()
    result = await detector.detect(["Just a simple sentence."], [])

    assert len(result) == 1
    assert result[0].segment_type == "narration"
    assert result[0].paragraph_index == 0
