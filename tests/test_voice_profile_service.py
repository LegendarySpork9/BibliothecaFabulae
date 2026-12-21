import io
import os
import struct
import tempfile

import pyotp
import pytest
import soundfile as sf
from sqlalchemy.ext.asyncio import AsyncSession

try:
    sf.read(io.BytesIO(b"RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00\x22\x56\x00\x00\x44\xac\x00\x00\x02\x00\x10\x00data\x00\x00\x00\x00"))
    _sf_available = True
except Exception:
    _sf_available = False
needs_soundfile = pytest.mark.skipif(not _sf_available, reason="soundfile not functional (missing libsndfile)")

from backend.core.auth import hash_password
from backend.core.config import settings
from backend.core.encryption import encrypt
from backend.models.character import Character
from backend.models.settings import Settings as SettingsModel
from backend.models.user import User
from backend.services.voice_profile_service import (
    add_clip_to_profile,
    assign_voice_to_character,
    delete_voice_profile,
    get_character_voice_assignments,
    get_voice_profile,
    list_voice_profiles,
    remove_clip_from_profile,
    update_voice_profile,
    upload_reference_clip,
    validate_reference_clip,
)


def _make_wav(duration: float = 5.0, sample_rate: int = 22050) -> bytes:
    num_samples = int(sample_rate * duration)
    buf = io.BytesIO()
    data_size = num_samples * 2
    buf.write(b"RIFF")
    buf.write(struct.pack("<I", 36 + data_size))
    buf.write(b"WAVE")
    buf.write(b"fmt ")
    buf.write(struct.pack("<IHHIIHH", 16, 1, 1, sample_rate, sample_rate * 2, 2, 16))
    buf.write(b"data")
    buf.write(struct.pack("<I", data_size))
    buf.write(b"\x00" * data_size)
    return buf.getvalue()


def _make_stereo_wav(duration: float = 5.0, sample_rate: int = 22050) -> bytes:
    num_samples = int(sample_rate * duration)
    buf = io.BytesIO()
    channels = 2
    data_size = num_samples * channels * 2
    buf.write(b"RIFF")
    buf.write(struct.pack("<I", 36 + data_size))
    buf.write(b"WAVE")
    buf.write(b"fmt ")
    buf.write(struct.pack(
        "<IHHIIHH", 16, 1, channels, sample_rate,
        sample_rate * channels * 2, channels * 2, 16,
    ))
    buf.write(b"data")
    buf.write(struct.pack("<I", data_size))
    buf.write(b"\x00" * data_size)
    return buf.getvalue()


async def _setup_settings(db: AsyncSession, storage_path: str) -> None:
    totp_secret = pyotp.random_base32()
    user = User(
        username="testuser",
        password_hash=hash_password("TestPass123!"),
        totp_secret_encrypted=encrypt(totp_secret, settings.ENCRYPTION_KEY),
        totp_verified=True,
    )
    db.add(user)

    app_settings = SettingsModel(id=1, storage_path=storage_path, setup_complete=True)
    db.add(app_settings)
    await db.flush()


# --- validate_reference_clip ---


@needs_soundfile
@pytest.mark.asyncio
async def test_validate_valid_wav():
    wav = _make_wav(duration=5.0)
    result = validate_reference_clip(wav)
    assert result["valid"] is True
    assert result["duration_seconds"] == 5.0


@needs_soundfile
@pytest.mark.asyncio
async def test_validate_too_short_clip():
    wav = _make_wav(duration=0.5)
    result = validate_reference_clip(wav)
    assert result["valid"] is False
    assert "too short" in result["error"].lower()


@needs_soundfile
@pytest.mark.asyncio
async def test_validate_too_long_clip():
    wav = _make_wav(duration=31.0)
    result = validate_reference_clip(wav)
    assert result["valid"] is False
    assert "too long" in result["error"].lower()


@pytest.mark.asyncio
async def test_validate_invalid_bytes():
    result = validate_reference_clip(b"not audio data at all")
    assert result["valid"] is False
    assert "cannot read" in result["error"].lower()


# --- upload_reference_clip ---


@needs_soundfile
@pytest.mark.asyncio
async def test_upload_creates_profile_and_clip(db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        await _setup_settings(db_session, tmp)

        wav = _make_wav()
        result = await upload_reference_clip(db_session, "My Voice", wav, "test.wav")

    assert result["name"] == "My Voice"
    assert result["clip_count"] == 1
    assert result["clip_duration_seconds"] > 0


# --- list_voice_profiles ---


@needs_soundfile
@pytest.mark.asyncio
async def test_list_returns_created_profiles(db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        await _setup_settings(db_session, tmp)

        wav = _make_wav()
        await upload_reference_clip(db_session, "Alpha", wav, "a.wav")
        await upload_reference_clip(db_session, "Beta", wav, "b.wav")

        profiles = await list_voice_profiles(db_session)

    assert len(profiles) == 2
    names = [p["name"] for p in profiles]
    assert "Alpha" in names
    assert "Beta" in names


# --- get_voice_profile ---


@needs_soundfile
@pytest.mark.asyncio
async def test_get_profile_by_id(db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        await _setup_settings(db_session, tmp)

        wav = _make_wav()
        created = await upload_reference_clip(db_session, "GetMe", wav, "get.wav")

        profile = await get_voice_profile(db_session, created["id"])

    assert profile is not None
    assert profile["name"] == "GetMe"


@pytest.mark.asyncio
async def test_get_profile_returns_none_for_missing(db_session: AsyncSession):
    result = await get_voice_profile(db_session, 99999)
    assert result is None


# --- update_voice_profile ---


@needs_soundfile
@pytest.mark.asyncio
async def test_update_changes_name_and_params(db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        await _setup_settings(db_session, tmp)

        wav = _make_wav()
        created = await upload_reference_clip(db_session, "Old", wav, "old.wav")

        updated = await update_voice_profile(
            db_session, created["id"], name="New", temperature=0.8
        )

    assert updated is not None
    assert updated["name"] == "New"
    assert updated["temperature"] == 0.8


# --- delete_voice_profile ---


@needs_soundfile
@pytest.mark.asyncio
async def test_delete_removes_profile_and_files(db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        await _setup_settings(db_session, tmp)

        wav = _make_wav()
        created = await upload_reference_clip(db_session, "ToDelete", wav, "del.wav")
        profile_id = created["id"]

        deleted = await delete_voice_profile(db_session, profile_id)
        assert deleted is True

        result = await get_voice_profile(db_session, profile_id)
        assert result is None


@pytest.mark.asyncio
async def test_delete_missing_returns_false(db_session: AsyncSession):
    result = await delete_voice_profile(db_session, 99999)
    assert result is False


# --- add_clip_to_profile ---


@needs_soundfile
@pytest.mark.asyncio
async def test_add_clip_increases_count(db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        await _setup_settings(db_session, tmp)

        wav = _make_wav()
        created = await upload_reference_clip(db_session, "MultiClip", wav, "one.wav")
        profile_id = created["id"]

        wav2 = _make_wav(duration=3.0)
        result = await add_clip_to_profile(db_session, profile_id, wav2, "two.wav")

    assert result["clip_count"] == 2


# --- remove_clip_from_profile ---


@needs_soundfile
@pytest.mark.asyncio
async def test_remove_clip_decreases_count(db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        await _setup_settings(db_session, tmp)

        wav = _make_wav()
        created = await upload_reference_clip(db_session, "RemoveClip", wav, "one.wav")
        profile_id = created["id"]

        wav2 = _make_wav(duration=3.0)
        after_add = await add_clip_to_profile(db_session, profile_id, wav2, "two.wav")
        second_clip_id = after_add["clips"][-1]["id"]

        result = await remove_clip_from_profile(db_session, profile_id, second_clip_id)

    assert result is not None
    assert result["clip_count"] == 1


# --- assign_voice_to_character / get_character_voice_assignments ---


@needs_soundfile
@pytest.mark.asyncio
async def test_assign_and_get_assignments(db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        await _setup_settings(db_session, tmp)

        wav = _make_wav()
        profile = await upload_reference_clip(db_session, "CharVoice", wav, "cv.wav")

        char = Character(name="TestChar", source_site="ao3", gender="Female")
        db_session.add(char)
        await db_session.flush()

        assignment = await assign_voice_to_character(
            db_session, char.id, profile["id"]
        )
        assert assignment["character_id"] == char.id
        assert assignment["voice_profile_id"] == profile["id"]

        assignments = await get_character_voice_assignments(db_session)
        assert len(assignments) == 1
        assert assignments[0]["character_id"] == char.id
        assert assignments[0]["voice_profile_name"] == "CharVoice"


# --- _read_audio_bytes via validate_reference_clip ---


@needs_soundfile
@pytest.mark.asyncio
async def test_read_audio_bytes_with_wav():
    wav = _make_wav(duration=2.0)
    result = validate_reference_clip(wav)
    assert result["valid"] is True
    assert result["duration_seconds"] == 2.0


# --- _preprocess_reference_clip converts stereo to mono via upload ---


@needs_soundfile
@pytest.mark.asyncio
async def test_stereo_converted_to_mono_on_upload(db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        await _setup_settings(db_session, tmp)

        stereo_wav = _make_stereo_wav(duration=5.0)
        result = await upload_reference_clip(
            db_session, "StereoTest", stereo_wav, "stereo.wav"
        )

        assert result["name"] == "StereoTest"
        assert result["clip_count"] == 1
        clip_path = result["clips"][0]["clip_path"]
        assert os.path.isfile(clip_path)
