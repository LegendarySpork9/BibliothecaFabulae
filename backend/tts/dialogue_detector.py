# Load libraries
import asyncio
import logging
import os
import re
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass

logger = logging.getLogger(__name__)

SPEECH_VERBS = re.compile(
    r'\b(said|asked|replied|whispered|shouted|yelled|murmured|muttered|exclaimed|'
    r'answered|called|cried|demanded|growled|hissed|laughed|screamed|sighed|snapped|'
    r'spoke|stated|suggested|told|warned|added|admitted|agreed|announced|argued|'
    r'begged|bellowed|breathed|chuckled|commanded|commented|complained|confessed|'
    r'continued|croaked|declared|drawled|echoed|explained|gasped|giggled|grinned|'
    r'groaned|grumbled|huffed|insisted|interrupted|joked|mocked|moaned|mumbled|'
    r'noted|objected|offered|ordered|panted|pleaded|prompted|proposed|protested|'
    r'questioned|quoted|rasped|reasoned|remarked|repeated|responded|retorted|'
    r'roared|sang|scoffed|scolded|shrieked|slurred|smiled|sneered|snickered|'
    r'sobbed|spluttered|stammered|stuttered|teased|urged|uttered|ventured|'
    r'wailed|wheezed|whimpered|whined)\b',
    re.IGNORECASE,
)

QUOTE_PATTERN = re.compile(r'["“”‘’«»]')
OPEN_QUOTES = {'"', '“', '«'}
CLOSE_QUOTES = {'"', '”', '»'}


# Holds the dialogue attribution result for a single paragraph
@dataclass
class ParagraphAttribution:
    paragraph_index: int
    segment_type: str
    speaker_name: str | None = None
    confidence: float = 0.0


# Abstract base class for dialogue detection strategies
class DialogueDetector(ABC):
    @abstractmethod
    async def detect(
        self,
        paragraphs: list[str],
        characters: list[dict],
    ) -> list[ParagraphAttribution]:
        ...


_speaker_alias_cache: dict[str, int | None] = {}


# Matches a speaker name to a character using exact, partial, and alias lookups
def _match_speaker_to_character(
    speaker_name: str,
    characters: list[dict],
) -> dict | None:
    if not speaker_name or not characters:
        return None

    name_lower = speaker_name.lower().strip()

    for char in characters:
        if char["name"].lower() == name_lower:
            return char

    for char in characters:
        char_lower = char["name"].lower()

        if name_lower in char_lower or char_lower in name_lower:
            return char

    for char in characters:
        char_parts = char["name"].lower().split()

        if any(part == name_lower for part in char_parts):
            return char

    if name_lower in _speaker_alias_cache:
        alias_char_id = _speaker_alias_cache[name_lower]

        if alias_char_id is not None:
            for char in characters:
                if char.get("id") == alias_char_id:
                    return char

    return None


# Loads speaker name to character mappings from the database into the alias cache
def load_speaker_aliases() -> None:
    import sqlite3
    import os

    db_path = os.environ.get("DATABASE_PATH", "data/bibliothecafabulae.db")

    if not os.path.exists(db_path):
        for candidate in ["./data/bibliothecafabulae.db", "/app/data/bibliothecafabulae.db"]:
            if os.path.exists(candidate):
                db_path = candidate
                break

    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT speaker_name, character_id FROM speaker_name_aliases")
        _speaker_alias_cache.clear()

        for row in cursor.fetchall():
            _speaker_alias_cache[row[0].lower().strip()] = row[1]

        conn.close()

    except Exception:
        pass


# Infers a character's gender from pronoun usage counts
def _gender_from_pronouns(he_count: int, she_count: int, they_count: int) -> str | None:
    total = he_count + she_count + they_count

    if total == 0:
        return None

    if he_count > she_count and he_count > they_count:
        return "Male"
    
    if she_count > he_count and she_count > they_count:
        return "Female"

    return None


# Maps a gender string to the corresponding dialogue segment type
def _segment_type_from_gender(gender: str | None) -> str:
    if gender is None:
        return "unknown_dialogue"

    gender_lower = gender.lower()

    if gender_lower in ("male", "m"):
        return "male_dialogue"
    
    if gender_lower in ("female", "f"):
        return "female_dialogue"

    return "unknown_dialogue"


# Checks whether a paragraph contains dialogue based on quote character count
def _has_dialogue(text: str) -> bool:
    quotes = QUOTE_PATTERN.findall(text)
    return len(quotes) >= 2


MALE_PRONOUNS = re.compile(r'\b(he|him|his)\b', re.IGNORECASE)
FEMALE_PRONOUNS = re.compile(r'\b(she|her)\b', re.IGNORECASE)


# Extracts the speaker name from a dialogue attribution tag near a speech verb
def _extract_speaker_from_tag(text: str, characters: list[dict]) -> str | None:
    match = SPEECH_VERBS.search(text)

    if not match:
        return None

    verb_pos = match.start()
    before = text[:verb_pos].strip()
    after = text[verb_pos + len(match.group()):].strip()

    for char in characters:
        name = char["name"]
        parts = name.split()

        for part in parts:
            pattern = re.compile(r'\b' + re.escape(part) + r'\b', re.IGNORECASE)
            window_before = before[-80:] if len(before) > 80 else before
            window_after = after[:80] if len(after) > 80 else after

            if pattern.search(window_before) or pattern.search(window_after):
                return name

    return None


# Detects the speaker's gender from pronouns near a speech verb
def _detect_pronoun_gender(text: str) -> str | None:
    match = SPEECH_VERBS.search(text)

    if not match:
        return None

    verb_pos = match.start()
    window = text[max(0, verb_pos - 30):verb_pos].strip()

    if FEMALE_PRONOUNS.search(window):
        return "Female"
    
    if MALE_PRONOUNS.search(window):
        return "Male"

    return None


# Dialogue detector using speech verb and pronoun heuristics
class HeuristicDetector(DialogueDetector):
    async def detect(
        self,
        paragraphs: list[str],
        characters: list[dict],
    ) -> list[ParagraphAttribution]:
        if not paragraphs:
            return []

        attributions: list[ParagraphAttribution] = []
        last_speaker: str | None = None

        for idx, text in enumerate(paragraphs):
            if not _has_dialogue(text):
                attributions.append(ParagraphAttribution(
                    paragraph_index=idx,
                    segment_type="narration",
                    confidence=0.9,
                ))
                continue

            speaker = _extract_speaker_from_tag(text, characters)

            if speaker:
                last_speaker = speaker

            elif last_speaker and _has_dialogue(text):
                candidates = [c["name"] for c in characters if c["name"] != last_speaker]

                if candidates:
                    speaker = candidates[0]
                    last_speaker = speaker

            if speaker:
                matched = _match_speaker_to_character(speaker, characters)
                gender = matched.get("gender") if matched else None
                segment_type = _segment_type_from_gender(gender)
                attributions.append(ParagraphAttribution(
                    paragraph_index=idx,
                    segment_type=segment_type,
                    speaker_name=matched["name"] if matched else speaker,
                    confidence=0.6,
                ))

            else:
                pronoun_gender = _detect_pronoun_gender(text)

                if pronoun_gender:
                    segment_type = _segment_type_from_gender(pronoun_gender)
                    attributions.append(ParagraphAttribution(
                        paragraph_index=idx,
                        segment_type=segment_type,
                        confidence=0.5,
                    ))

                else:
                    attributions.append(ParagraphAttribution(
                        paragraph_index=idx,
                        segment_type="unknown_dialogue",
                        confidence=0.3,
                    ))

        return attributions


# Dialogue detector using the BookNLP NLP pipeline for quote attribution
class BookNLPDetector(DialogueDetector):
    async def detect(
        self,
        paragraphs: list[str],
        characters: list[dict],
    ) -> list[ParagraphAttribution]:
        if not paragraphs:
            return []

        attributions = [
            ParagraphAttribution(
                paragraph_index=i,
                segment_type="narration",
                confidence=1.0,
            )
            for i in range(len(paragraphs))
        ]

        full_text = ""
        paragraph_boundaries: list[tuple[int, int]] = []

        for para in paragraphs:
            start = len(full_text)
            full_text += para + "\n\n"
            end = start + len(para)
            paragraph_boundaries.append((start, end))

        try:
            quotes, entities = await asyncio.to_thread(
                self._run_booknlp, full_text
            )

        except Exception:
            logger.exception("BookNLP processing failed, falling back to heuristic")
            fallback = HeuristicDetector()
            return await fallback.detect(paragraphs, characters)

        char_gender_map: dict[int, str | None] = {}
        char_name_map: dict[int, str] = {}

        for eid, entity in entities.items():
            char_name_map[eid] = entity.get("name", "")
            he = entity.get("he_count", 0)
            she = entity.get("she_count", 0)
            they = entity.get("they_count", 0)
            char_gender_map[eid] = _gender_from_pronouns(he, she, they)

        for quote in quotes:
            q_start = quote.get("quote_start", -1)
            q_end = quote.get("quote_end", -1)
            speaker_id = quote.get("speaker", -1)

            if q_start < 0 or q_end < 0:
                continue

            para_idx = self._find_paragraph(q_start, q_end, paragraph_boundaries)
            if para_idx is None:
                continue

            speaker_name = char_name_map.get(speaker_id)
            mention = quote.get("speaker_name", "")
            matched_char = _match_speaker_to_character(speaker_name, characters) if speaker_name else None

            if not matched_char and mention:
                matched_char = _match_speaker_to_character(mention, characters)

            if matched_char and matched_char.get("gender"):
                gender = matched_char["gender"]

            elif speaker_id in char_gender_map and char_gender_map[speaker_id]:
                gender = char_gender_map[speaker_id]

            elif mention.lower() in ("she", "her"):
                gender = "Female"

            elif mention.lower() in ("he", "him", "his"):
                gender = "Male"

            else:
                gender = None

            segment_type = _segment_type_from_gender(gender)

            attr = attributions[para_idx]
            new_speaker = matched_char["name"] if matched_char else (speaker_name or mention)
            new_char_id = matched_char.get("id") if matched_char else None
            prev_char_id = getattr(attr, "_char_id", None)

            if (attr.segment_type != "narration"
                    and attr.speaker_name
                    and new_char_id and prev_char_id
                    and new_char_id != prev_char_id):
                attr.segment_type = "narration"
                attr.speaker_name = None
                attr._char_id = None
                attr.confidence = 1.0
                
            elif attr.segment_type == "narration" or quote.get("confidence", 0.5) > attr.confidence:
                attr.segment_type = segment_type
                attr.speaker_name = new_speaker
                attr._char_id = new_char_id
                attr.confidence = quote.get("confidence", 0.7)

        return attributions

    _patched = False

    @classmethod
    def _patch_booknlp_compat(cls):
        if cls._patched:
            return
        
        cls._patched = True

        import torch

        _original_load = torch.nn.Module.load_state_dict

        def _lenient_load(self, state_dict, strict=True, **kw):
            return _original_load(self, state_dict, strict=False, **kw)

        torch.nn.Module.load_state_dict = _lenient_load

    def _run_booknlp(self, text: str) -> tuple[list[dict], dict]:
        from booknlp.booknlp import BookNLP

        self._patch_booknlp_compat()
        model = BookNLP("en", {"pipeline": "entity,quote", "model": "small"})

        with tempfile.TemporaryDirectory() as tmpdir:
            input_path = os.path.join(tmpdir, "chapter.txt")

            with open(input_path, "w", encoding="utf-8") as f:
                f.write(text)

            output_dir = os.path.join(tmpdir, "output")
            os.makedirs(output_dir)

            model.process(input_path, output_dir, "chapter")

            token_byte_map = self._parse_token_bytes(output_dir)
            quotes = self._parse_quotes(output_dir, token_byte_map)
            entities = self._parse_entities(output_dir)

        return quotes, entities

    def _parse_token_bytes(self, output_dir: str) -> dict[int, int]:
        tokens_file = os.path.join(output_dir, "chapter.tokens")

        if not os.path.exists(tokens_file):
            return {}

        mapping = {}

        with open(tokens_file, "r", encoding="utf-8") as f:
            header = f.readline()

            for line in f:
                parts = line.strip().split("\t")

                if len(parts) < 8:
                    continue

                try:
                    token_id = int(parts[3])
                    byte_onset = int(parts[6])
                    mapping[token_id] = byte_onset

                except (ValueError, IndexError):
                    continue

        return mapping

    def _parse_quotes(self, output_dir: str, token_byte_map: dict[int, int]) -> list[dict]:
        quotes_file = os.path.join(output_dir, "chapter.quotes")

        if not os.path.exists(quotes_file):
            return []

        quotes = []

        with open(quotes_file, "r", encoding="utf-8") as f:
            header = f.readline().strip().split("\t")

            for line in f:
                parts = line.strip().split("\t")

                if len(parts) < len(header):
                    continue

                row = dict(zip(header, parts))
                
                try:
                    q_start_token = int(row.get("quote_start", -1))
                    q_end_token = int(row.get("quote_end", -1))
                    byte_start = token_byte_map.get(q_start_token, -1)
                    byte_end = token_byte_map.get(q_end_token, -1)
                    quotes.append({
                        "quote_start": byte_start,
                        "quote_end": byte_end,
                        "speaker": int(row.get("char_id", -1)),
                        "speaker_name": row.get("mention_phrase", ""),
                        "confidence": 0.7,
                    })

                except (ValueError, KeyError):
                    continue

        return quotes

    def _parse_entities(self, output_dir: str) -> dict:
        entities_file = os.path.join(output_dir, "chapter.entities")

        if not os.path.exists(entities_file):
            return {}

        entities: dict[int, dict] = {}
        
        with open(entities_file, "r", encoding="utf-8") as f:
            header = f.readline()

            for line in f:
                parts = line.strip().split("\t")

                if len(parts) < 6:
                    continue

                try:
                    char_id = int(parts[0])
                    prop = parts[3]
                    text = parts[5]

                    if char_id < 0:
                        continue

                    if char_id not in entities:
                        entities[char_id] = {"name": text, "he_count": 0, "she_count": 0, "they_count": 0}

                    if prop == "PROP" and entities[char_id]["name"].startswith("Character_"):
                        entities[char_id]["name"] = text

                except (ValueError, IndexError):
                    continue

        return entities

    @staticmethod
    def _find_paragraph(
        q_start: int,
        q_end: int,
        boundaries: list[tuple[int, int]],
    ) -> int | None:
        q_mid = (q_start + q_end) // 2

        for idx, (p_start, p_end) in enumerate(boundaries):
            if p_start <= q_mid <= p_end:
                return idx

        return None


# Checks whether the BookNLP library is importable
def _booknlp_available() -> bool:
    try:
        from booknlp.booknlp import BookNLP  # noqa: F401
        return True
    
    except Exception:
        return False


# Returns the best available dialogue detector instance
def get_detector() -> DialogueDetector:
    if _booknlp_available():
        logger.info("Using BookNLP dialogue detector", extra={"event_type": "tts"})
        return BookNLPDetector()

    logger.info("BookNLP not available, using heuristic dialogue detector", extra={"event_type": "tts"})
    return HeuristicDetector()
