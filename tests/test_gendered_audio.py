import os
import tempfile
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.audio import AudioCache
from backend.models.fic import Chapter, Fic
from backend.models.settings import Settings
from backend.tts.edge_tts_engine import (
    extract_paragraph_texts,
    generate_gendered_chapter_audio,
)


# --- generate_gendered_chapter_audio ---


@pytest.mark.asyncio
async def test_gendered_audio_empty_chapter():
    html = "<html><body></body></html>"
    attributions = []
    voice_config = {
        "narrator": "en-US-AriaNeural",
        "male": "en-US-GuyNeural",
        "female": "en-US-JennyNeural",
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        count, size = await generate_gendered_chapter_audio(
            html, attributions, voice_config, tmpdir
        )
        assert count == 0
        assert size == 0


@pytest.mark.asyncio
async def test_gendered_audio_voice_selection():
    html = """<html><body>
<p>The morning was quiet.</p>
<p>Clark spoke up.</p>
<p>Martha replied softly.</p>
</body></html>"""

    attributions = [
        {"paragraph_index": 0, "segment_type": "narration"},
        {"paragraph_index": 1, "segment_type": "male_dialogue"},
        {"paragraph_index": 2, "segment_type": "female_dialogue"},
    ]
    voice_config = {
        "narrator": "narrator-voice",
        "male": "male-voice",
        "female": "female-voice",
    }

    voices_used = []

    async def mock_generate(text, voice, output_path, retries=3):
        voices_used.append(voice)
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(b"\x00" * 100)
        return 100

    with tempfile.TemporaryDirectory() as tmpdir:
        with patch(
            "backend.tts.edge_tts_engine.generate_paragraph_audio",
            side_effect=mock_generate,
        ):
            count, size = await generate_gendered_chapter_audio(
                html, attributions, voice_config, tmpdir
            )

    assert count == 3
    assert voices_used[0] == "narrator-voice"
    assert voices_used[1] == "male-voice"
    assert voices_used[2] == "female-voice"


@pytest.mark.asyncio
async def test_gendered_audio_unknown_defaults_to_narrator():
    html = """<html><body>
<p>Someone spoke from the shadows.</p>
</body></html>"""

    attributions = [
        {"paragraph_index": 0, "segment_type": "unknown_dialogue"},
    ]
    voice_config = {
        "narrator": "narrator-voice",
        "male": "male-voice",
        "female": "female-voice",
    }

    voices_used = []

    async def mock_generate(text, voice, output_path, retries=3):
        voices_used.append(voice)
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(b"\x00" * 100)
        return 100

    with tempfile.TemporaryDirectory() as tmpdir:
        with patch(
            "backend.tts.edge_tts_engine.generate_paragraph_audio",
            side_effect=mock_generate,
        ):
            await generate_gendered_chapter_audio(
                html, attributions, voice_config, tmpdir
            )

    assert voices_used[0] == "narrator-voice"


@pytest.mark.asyncio
async def test_gendered_audio_unknown_with_custom_voice():
    html = """<html><body>
<p>Someone spoke from the shadows.</p>
</body></html>"""

    attributions = [
        {"paragraph_index": 0, "segment_type": "unknown_dialogue"},
    ]
    voice_config = {
        "narrator": "narrator-voice",
        "male": "male-voice",
        "female": "female-voice",
        "unknown": "unknown-voice",
    }

    voices_used = []

    async def mock_generate(text, voice, output_path, retries=3):
        voices_used.append(voice)
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(b"\x00" * 100)
        return 100

    with tempfile.TemporaryDirectory() as tmpdir:
        with patch(
            "backend.tts.edge_tts_engine.generate_paragraph_audio",
            side_effect=mock_generate,
        ):
            await generate_gendered_chapter_audio(
                html, attributions, voice_config, tmpdir
            )

    assert voices_used[0] == "unknown-voice"


@pytest.mark.asyncio
async def test_gendered_audio_missing_attribution_defaults_to_narrator():
    html = """<html><body>
<p>A paragraph with no attribution entry.</p>
</body></html>"""

    attributions = []
    voice_config = {
        "narrator": "narrator-voice",
        "male": "male-voice",
        "female": "female-voice",
    }

    voices_used = []

    async def mock_generate(text, voice, output_path, retries=3):
        voices_used.append(voice)
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(b"\x00" * 100)
        return 100

    with tempfile.TemporaryDirectory() as tmpdir:
        with patch(
            "backend.tts.edge_tts_engine.generate_paragraph_audio",
            side_effect=mock_generate,
        ):
            await generate_gendered_chapter_audio(
                html, attributions, voice_config, tmpdir
            )

    assert voices_used[0] == "narrator-voice"


@pytest.mark.asyncio
async def test_gendered_audio_progress_callback():
    html = """<html><body>
<p>First paragraph.</p>
<p>Second paragraph.</p>
</body></html>"""

    attributions = [
        {"paragraph_index": 0, "segment_type": "narration"},
        {"paragraph_index": 1, "segment_type": "narration"},
    ]
    voice_config = {"narrator": "v", "male": "v", "female": "v"}

    progress_calls = []

    async def mock_generate(text, voice, output_path, retries=3):
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(b"\x00" * 50)
        return 50

    async def on_progress(completed, total):
        progress_calls.append((completed, total))

    with tempfile.TemporaryDirectory() as tmpdir:
        with patch(
            "backend.tts.edge_tts_engine.generate_paragraph_audio",
            side_effect=mock_generate,
        ):
            await generate_gendered_chapter_audio(
                html, attributions, voice_config, tmpdir, on_progress
            )

    assert len(progress_calls) == 2
    assert progress_calls[0] == (1, 2)
    assert progress_calls[1] == (2, 2)


@pytest.mark.asyncio
async def test_gendered_audio_file_naming():
    html = """<html><body>
<p>First.</p>
<p>Second.</p>
<p>Third.</p>
</body></html>"""

    attributions = [
        {"paragraph_index": 0, "segment_type": "narration"},
        {"paragraph_index": 1, "segment_type": "male_dialogue"},
        {"paragraph_index": 2, "segment_type": "female_dialogue"},
    ]
    voice_config = {"narrator": "v", "male": "v", "female": "v"}

    async def mock_generate(text, voice, output_path, retries=3):
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(b"\x00" * 50)
        return 50

    with tempfile.TemporaryDirectory() as tmpdir:
        with patch(
            "backend.tts.edge_tts_engine.generate_paragraph_audio",
            side_effect=mock_generate,
        ):
            count, _ = await generate_gendered_chapter_audio(
                html, attributions, voice_config, tmpdir
            )

        assert count == 3
        assert os.path.exists(os.path.join(tmpdir, "p0000.mp3"))
        assert os.path.exists(os.path.join(tmpdir, "p0001.mp3"))
        assert os.path.exists(os.path.join(tmpdir, "p0002.mp3"))
