import asyncio
import json
import logging
import os
import re
import shutil
from collections.abc import Awaitable, Callable

import edge_tts
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

_voice_cache: list[dict] | None = None
_voice_lock = asyncio.Lock()
_pause_file: str | None = None

PREVIEW_TEXT = "Hello, this is a preview of this voice. How does it sound to you?"
SEPARATOR_PATTERN = re.compile(r'^[\s*~\-=_·•—–#+.]{1,10}$')


async def list_voices() -> list[dict]:
    global _voice_cache

    async with _voice_lock:
        if _voice_cache is not None:
            return _voice_cache

        raw = await edge_tts.list_voices()
        _voice_cache = [
            {
                "short_name": v["ShortName"],
                "friendly_name": v["FriendlyName"],
                "locale": v["Locale"],
                "gender": v["Gender"],
            }
            for v in raw
        ]
        logger.info("Loaded edge-tts voices", extra={"event_type": "tts", "details": json.dumps({"voice_count": len(_voice_cache)})})

    return _voice_cache


async def search_voices(
    query: str | None = None,
    locale: str | None = None,
    gender: str | None = None,
) -> list[dict]:
    voices = await list_voices()

    if locale:
        locale_lower = locale.lower()
        voices = [v for v in voices if v["locale"].lower().startswith(locale_lower)]

    if gender:
        gender_lower = gender.lower()
        voices = [v for v in voices if v["gender"].lower() == gender_lower]

    if query:
        query_lower = query.lower()
        voices = [
            v
            for v in voices
            if query_lower in v["short_name"].lower()
            or query_lower in v["friendly_name"].lower()
            or query_lower in v["locale"].lower()
        ]

    return voices


def is_separator(text: str) -> bool:
    return bool(SEPARATOR_PATTERN.match(text.strip()))


def extract_paragraph_texts(html_content: str) -> list[str]:
    soup = BeautifulSoup(html_content, "lxml")
    paragraphs: list[str] = []

    for p in soup.find_all("p"):
        text = p.get_text(strip=True)

        if text:
            paragraphs.append(text)

    return paragraphs


def _generate_silent_mp3(path: str, duration_seconds: float = 2.5) -> None:
    # MPEG1 Layer 3, 128kbps, 44100Hz, stereo — each frame is 417 bytes covering ~26ms
    frame_header = bytes([0xFF, 0xFB, 0x90, 0x00])
    frame_padding = b'\x00' * 413
    silent_frame = frame_header + frame_padding
    frame_count = int(duration_seconds / 0.026)

    with open(path, "wb") as f:
        for _ in range(frame_count):
            f.write(silent_frame)


async def _get_pause_file(voice: str, storage_dir: str) -> str:
    global _pause_file

    if _pause_file and os.path.exists(_pause_file):
        return _pause_file

    pause_dir = os.path.join(storage_dir, "_pauses")
    os.makedirs(pause_dir, exist_ok=True)
    path = os.path.join(pause_dir, "pause.mp3")

    if not os.path.exists(path):
        _generate_silent_mp3(path, duration_seconds=2.5)

    _pause_file = path
    return path


async def generate_paragraph_audio(
    text: str,
    voice: str,
    output_path: str,
    retries: int = 3,
) -> int:
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    for attempt in range(retries):
        try:
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save(output_path)

            return os.path.getsize(output_path)
        
        except Exception:
            if attempt < retries - 1:
                delay = 2 ** attempt
                logger.warning(
                    "edge-tts synthesis attempt failed, retrying",
                    extra={"event_type": "tts", "details": json.dumps({"attempt": attempt + 1, "voice": voice, "retry_delay_s": delay})},
                )
                await asyncio.sleep(delay)

            else:
                raise


async def generate_chapter_audio(
    chapter_html: str,
    voice: str,
    output_dir: str,
    on_progress: Callable[[int, int], Awaitable[None]] | None = None,
) -> tuple[int, int]:
    paragraphs = extract_paragraph_texts(chapter_html)
    total = len(paragraphs)

    if total == 0:
        return 0, 0

    os.makedirs(output_dir, exist_ok=True)
    total_bytes = 0

    try:
        pause_file = await _get_pause_file(voice, os.path.dirname(output_dir))

    except Exception:
        logger.warning("Failed to generate pause file", extra={"event_type": "tts"})
        pause_file = None

    for idx, text in enumerate(paragraphs):
        output_path = os.path.join(output_dir, f"p{idx:04d}.mp3")

        if is_separator(text):
            if pause_file and os.path.exists(pause_file):
                shutil.copy2(pause_file, output_path)
                total_bytes += os.path.getsize(output_path)

            else:
                size = await generate_paragraph_audio(
                    "Scene break.", voice, output_path
                )
                total_bytes += size
                
        else:
            size = await generate_paragraph_audio(text, voice, output_path)
            total_bytes += size

        if on_progress:
            await on_progress(idx + 1, total)

    return total, total_bytes


async def generate_gendered_chapter_audio(
    chapter_html: str,
    attributions: list[dict],
    voice_config: dict,
    output_dir: str,
    on_progress: Callable[[int, int], Awaitable[None]] | None = None,
) -> tuple[int, int]:
    paragraphs = extract_paragraph_texts(chapter_html)
    total = len(paragraphs)

    if total == 0:
        return 0, 0

    os.makedirs(output_dir, exist_ok=True)
    total_bytes = 0

    attr_map = {a["paragraph_index"]: a["segment_type"] for a in attributions}

    voice_lookup = {
        "narration": voice_config["narrator"],
        "male_dialogue": voice_config["male"],
        "female_dialogue": voice_config["female"],
        "unknown_dialogue": voice_config.get("unknown") or voice_config["narrator"],
    }

    default_voice = voice_config["narrator"]

    try:
        pause_file = await _get_pause_file(default_voice, os.path.dirname(output_dir))

    except Exception:
        logger.warning("Failed to generate pause file", extra={"event_type": "tts"})
        pause_file = None

    for idx, text in enumerate(paragraphs):
        output_path = os.path.join(output_dir, f"p{idx:04d}.mp3")

        if is_separator(text):
            if pause_file and os.path.exists(pause_file):
                shutil.copy2(pause_file, output_path)
                total_bytes += os.path.getsize(output_path)

            else:
                size = await generate_paragraph_audio(
                    "Scene break.", default_voice, output_path
                )
                total_bytes += size

        else:
            segment_type = attr_map.get(idx, "narration")
            voice = voice_lookup.get(segment_type, default_voice)
            size = await generate_paragraph_audio(text, voice, output_path)
            total_bytes += size

        if on_progress:
            await on_progress(idx + 1, total)

    return total, total_bytes


async def generate_preview(voice: str, output_path: str) -> int:
    return await generate_paragraph_audio(PREVIEW_TEXT, voice, output_path)
