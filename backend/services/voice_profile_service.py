# Load libraries
import io
import logging
import os
import shutil

import soundfile as sf
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.utils import utcnow
from backend.models.character import Character, FicCharacter
from backend.models.settings import Settings
from backend.models.voice_profile import CharacterVoiceAssignment, VoiceProfile, VoiceProfileClip

import numpy as np

logger = logging.getLogger(__name__)


# Trims leading/trailing silence and normalises audio level for reference clips
def _preprocess_reference_clip(data: np.ndarray, samplerate: int) -> np.ndarray:
    from pydub import AudioSegment
    from pydub.silence import detect_leading_silence

    if data.ndim > 1:
        data = data.mean(axis=1)

    pcm = (data * 32767).astype(np.int16)
    segment = AudioSegment(
        pcm.tobytes(), frame_rate=samplerate, sample_width=2, channels=1
    )

    start_trim = detect_leading_silence(segment, silence_threshold=-35)
    end_trim = detect_leading_silence(segment.reverse(), silence_threshold=-35)

    if start_trim + end_trim < len(segment):
        segment = segment[start_trim:len(segment) - end_trim]

    target_dbfs = -20.0
    change = target_dbfs - segment.dBFS

    if abs(change) > 0.5:
        segment = segment.apply_gain(change)

    samples = np.array(segment.get_array_of_samples(), dtype=np.float32) / 32767.0
    return samples


# Retrieves the configured storage path from application settings
async def _get_storage_path(db: AsyncSession) -> str:
    result = await db.execute(select(Settings).where(Settings.id == 1))
    settings_row = result.scalar_one_or_none()

    if settings_row is None or not settings_row.storage_path:
        raise ValueError("Storage path not configured")

    return settings_row.storage_path


# Converts a voice profile clip to a serialisable dictionary
def _clip_to_dict(clip: VoiceProfileClip) -> dict:
    return {
        "id": clip.id,
        "clip_path": clip.clip_path,
        "clip_duration_seconds": clip.clip_duration_seconds,
        "clip_order": clip.clip_order,
        "original_filename": clip.original_filename,
        "created_at": clip.created_at.isoformat() if clip.created_at else None,
    }


# Converts a voice profile and its clips to a serialisable dictionary
def _profile_to_dict(profile: VoiceProfile, clips: list[VoiceProfileClip] | None = None) -> dict:
    clip_list = [_clip_to_dict(c) for c in clips] if clips else []
    total_duration = sum(c.clip_duration_seconds for c in clips) if clips else profile.clip_duration_seconds

    return {
        "id": profile.id,
        "name": profile.name,
        "reference_clip_path": profile.reference_clip_path,
        "clip_duration_seconds": profile.clip_duration_seconds,
        "total_clip_duration": round(total_duration, 2),
        "clip_count": len(clip_list),
        "clips": clip_list,
        "source_type": profile.source_type,
        "source_metadata": profile.source_metadata,
        "temperature": profile.temperature,
        "repetition_penalty": profile.repetition_penalty,
        "top_k": profile.top_k,
        "top_p": profile.top_p,
        "speed": profile.speed,
        "gpt_cond_len": profile.gpt_cond_len,
        "cleanup_voice": profile.cleanup_voice,
        "seed": profile.seed,
        "created_at": profile.created_at.isoformat() if profile.created_at else None,
        "updated_at": profile.updated_at.isoformat() if profile.updated_at else None,
    }


# Creates a new voice profile record in the database
async def create_voice_profile(
    db: AsyncSession,
    name: str,
    clip_path: str,
    source_type: str = "upload",
    source_metadata: str | None = None,
    clip_duration: float = 0.0,
) -> dict:
    logger.info("Creating voice profile: \"%s\"", name)
    profile = VoiceProfile(
        name=name,
        reference_clip_path=clip_path,
        clip_duration_seconds=clip_duration,
        source_type=source_type,
        source_metadata=source_metadata,
    )
    db.add(profile)
    await db.flush()

    return _profile_to_dict(profile)


# Retrieves a single voice profile with its clips by ID
async def get_voice_profile(db: AsyncSession, profile_id: int) -> dict | None:
    result = await db.execute(
        select(VoiceProfile).where(VoiceProfile.id == profile_id)
    )
    profile = result.scalar_one_or_none()

    if profile is None:
        return None

    clips = await _get_profile_clips(db, profile_id)
    return _profile_to_dict(profile, clips)


# Loads all clips for a voice profile ordered by clip_order
async def _get_profile_clips(db: AsyncSession, profile_id: int) -> list[VoiceProfileClip]:
    result = await db.execute(
        select(VoiceProfileClip)
        .where(VoiceProfileClip.voice_profile_id == profile_id)
        .order_by(VoiceProfileClip.clip_order)
    )
    return list(result.scalars().all())


# Returns all voice profiles with their clips
async def list_voice_profiles(db: AsyncSession) -> list[dict]:
    result = await db.execute(
        select(VoiceProfile).order_by(VoiceProfile.name)
    )
    profiles = result.scalars().all()

    clip_result = await db.execute(
        select(VoiceProfileClip).order_by(VoiceProfileClip.voice_profile_id, VoiceProfileClip.clip_order)
    )
    all_clips = clip_result.scalars().all()
    clips_by_profile: dict[int, list[VoiceProfileClip]] = {}

    for clip in all_clips:
        clips_by_profile.setdefault(clip.voice_profile_id, []).append(clip)

    return [_profile_to_dict(p, clips_by_profile.get(p.id, [])) for p in profiles]


# Updates a voice profile's name or inference parameters
async def update_voice_profile(
    db: AsyncSession,
    profile_id: int,
    name: str | None = None,
    temperature: float | None = None,
    repetition_penalty: float | None = None,
    top_k: int | None = None,
    top_p: float | None = None,
    speed: float | None = None,
    gpt_cond_len: int | None = None,
    cleanup_voice: bool | None = None,
    seed: int | None = -1,
) -> dict | None:
    result = await db.execute(
        select(VoiceProfile).where(VoiceProfile.id == profile_id)
    )
    profile = result.scalar_one_or_none()

    if profile is None:
        return None

    if name is not None:
        profile.name = name

    if temperature is not None:
        profile.temperature = max(0.01, min(1.0, temperature))

    if repetition_penalty is not None:
        profile.repetition_penalty = max(1.0, min(20.0, repetition_penalty))

    if top_k is not None:
        profile.top_k = max(1, min(100, top_k))

    if top_p is not None:
        profile.top_p = max(0.1, min(1.0, top_p))

    if speed is not None:
        profile.speed = max(0.5, min(2.0, speed))

    if gpt_cond_len is not None:
        profile.gpt_cond_len = max(3, min(60, gpt_cond_len))

    if cleanup_voice is not None:
        profile.cleanup_voice = cleanup_voice

    if seed != -1:
        profile.seed = seed

    profile.updated_at = utcnow()
    await db.flush()

    clips = await _get_profile_clips(db, profile_id)
    return _profile_to_dict(profile, clips)


# Deletes a voice profile, its clips on disk, and any character assignments
async def delete_voice_profile(db: AsyncSession, profile_id: int) -> bool:
    result = await db.execute(
        select(VoiceProfile).where(VoiceProfile.id == profile_id)
    )
    profile = result.scalar_one_or_none()

    if profile is None:
        return False

    profile_name = profile.name
    logger.info("Deleting voice profile: \"%s\"", profile_name, extra={"event_type": "voice_profile"})
    profile_dir = os.path.dirname(profile.reference_clip_path)

    if os.path.isdir(profile_dir):
        shutil.rmtree(profile_dir, ignore_errors=True)

    logger.info('Voice profile deleted: "%s"', profile_name, extra={"event_type": "voice_profile"})

    await db.execute(
        delete(CharacterVoiceAssignment).where(
            CharacterVoiceAssignment.voice_profile_id == profile_id
        )
    )
    await db.delete(profile)
    await db.flush()

    return True


# Validates and saves an uploaded audio clip as a new voice profile
async def upload_reference_clip(
    db: AsyncSession,
    name: str,
    file_bytes: bytes,
    filename: str,
) -> dict:
    logger.info('Creating voice profile: "%s"', name, extra={"event_type": "voice_profile"})

    validation = validate_reference_clip(file_bytes)

    if not validation["valid"]:
        raise ValueError(validation["error"])

    profile = VoiceProfile(
        name=name,
        reference_clip_path="",
        clip_duration_seconds=validation["duration_seconds"],
        source_type="upload",
        source_metadata=filename,
    )
    db.add(profile)
    await db.flush()

    storage_path = await _get_storage_path(db)
    profile_dir = os.path.join(storage_path, "voice_profiles", str(profile.id))
    os.makedirs(profile_dir, exist_ok=True)
    clip_path = os.path.join(profile_dir, "clip_000.wav")

    data, samplerate = _read_audio_bytes(file_bytes)
    data = _preprocess_reference_clip(data, samplerate)
    sf.write(clip_path, data, samplerate)

    profile.reference_clip_path = clip_path
    await db.flush()

    clip_entry = VoiceProfileClip(
        voice_profile_id=profile.id,
        clip_path=clip_path,
        clip_duration_seconds=validation["duration_seconds"],
        clip_order=0,
        original_filename=filename,
    )
    db.add(clip_entry)
    await db.flush()

    logger.info('Voice profile created: "%s" (%ss)', name, validation["duration_seconds"], extra={"event_type": "voice_profile"})

    clips = await _get_profile_clips(db, profile.id)
    return _profile_to_dict(profile, clips)


# Adds a reference clip to an existing voice profile (max 10)
async def add_clip_to_profile(
    db: AsyncSession,
    profile_id: int,
    file_bytes: bytes,
    filename: str,
) -> dict:
    result = await db.execute(
        select(VoiceProfile).where(VoiceProfile.id == profile_id)
    )
    profile = result.scalar_one_or_none()
    
    if profile is None:
        raise ValueError("Voice profile not found")

    validation = validate_reference_clip(file_bytes)

    if not validation["valid"]:
        raise ValueError(validation["error"])

    existing_clips = await _get_profile_clips(db, profile_id)

    if len(existing_clips) >= 10:
        raise ValueError("Maximum 10 clips per profile")

    next_order = max((c.clip_order for c in existing_clips), default=-1) + 1

    storage_path = await _get_storage_path(db)
    profile_dir = os.path.join(storage_path, "voice_profiles", str(profile_id))
    os.makedirs(profile_dir, exist_ok=True)
    clip_path = os.path.join(profile_dir, f"clip_{next_order:03d}.wav")

    data, samplerate = _read_audio_bytes(file_bytes)
    data = _preprocess_reference_clip(data, samplerate)
    sf.write(clip_path, data, samplerate)

    clip_entry = VoiceProfileClip(
        voice_profile_id=profile_id,
        clip_path=clip_path,
        clip_duration_seconds=validation["duration_seconds"],
        clip_order=next_order,
        original_filename=filename,
    )
    db.add(clip_entry)
    await db.flush()

    profile.updated_at = utcnow()
    await db.flush()

    clips = await _get_profile_clips(db, profile_id)
    return _profile_to_dict(profile, clips)


# Removes a clip from a voice profile (cannot remove the last one)
async def remove_clip_from_profile(
    db: AsyncSession,
    profile_id: int,
    clip_id: int,
) -> dict | None:
    result = await db.execute(
        select(VoiceProfileClip).where(
            VoiceProfileClip.id == clip_id,
            VoiceProfileClip.voice_profile_id == profile_id,
        )
    )
    clip = result.scalar_one_or_none()

    if clip is None:
        return None

    existing_clips = await _get_profile_clips(db, profile_id)

    if len(existing_clips) <= 1:
        raise ValueError("Cannot remove the last clip")

    if os.path.isfile(clip.clip_path):
        os.unlink(clip.clip_path)

    await db.delete(clip)
    await db.flush()

    result = await db.execute(
        select(VoiceProfile).where(VoiceProfile.id == profile_id)
    )
    profile = result.scalar_one_or_none()

    if profile is None:
        return None

    remaining_clips = await _get_profile_clips(db, profile_id)

    if remaining_clips:
        profile.reference_clip_path = remaining_clips[0].clip_path
        profile.clip_duration_seconds = remaining_clips[0].clip_duration_seconds

    profile.updated_at = utcnow()
    await db.flush()

    return _profile_to_dict(profile, remaining_clips)


# Returns file paths for all clips belonging to a voice profile
async def get_all_clip_paths(db: AsyncSession, profile_id: int) -> list[str]:
    clips = await _get_profile_clips(db, profile_id)

    if clips:
        return [c.clip_path for c in clips if os.path.isfile(c.clip_path)]
    
    result = await db.execute(
        select(VoiceProfile.reference_clip_path).where(VoiceProfile.id == profile_id)
    )
    path = result.scalar_one_or_none()

    if path and os.path.isfile(path):
        return [path]
    
    return []


# Returns the XTTS inference parameters for a voice profile
async def get_inference_params(db: AsyncSession, profile_id: int) -> dict:
    result = await db.execute(
        select(VoiceProfile).where(VoiceProfile.id == profile_id)
    )
    profile = result.scalar_one_or_none()

    if profile is None:
        return {}
    
    return {
        "temperature": profile.temperature,
        "repetition_penalty": profile.repetition_penalty,
        "top_k": profile.top_k,
        "top_p": profile.top_p,
        "speed": profile.speed,
        "gpt_cond_len": profile.gpt_cond_len,
        "cleanup_voice": profile.cleanup_voice,
        "seed": profile.seed,
    }


# Reads audio bytes into a numpy array, falling back to pydub for MP3 and other formats
def _read_audio_bytes(file_bytes: bytes) -> tuple[np.ndarray, int]:
    try:
        return sf.read(io.BytesIO(file_bytes))
    
    except Exception:
        pass

    from pydub import AudioSegment as PydubSegment
    seg = PydubSegment.from_file(io.BytesIO(file_bytes))
    seg = seg.set_channels(1)
    samples = np.array(seg.get_array_of_samples(), dtype=np.float64)
    samples /= 2 ** (seg.sample_width * 8 - 1)
    return samples, seg.frame_rate


# Validates that an audio clip is readable and within duration limits
def validate_reference_clip(file_bytes: bytes) -> dict:
    try:
        data, samplerate = _read_audio_bytes(file_bytes)

    except Exception as e:
        return {"valid": False, "error": f"Cannot read audio file: {e}"}

    duration = len(data) / samplerate

    if duration < 1:
        return {"valid": False, "error": f"Clip too short ({duration:.1f}s). Minimum 1 second."}

    if duration > 30:
        return {"valid": False, "error": f"Clip too long ({duration:.1f}s). Maximum 30 seconds."}

    return {"valid": True, "duration_seconds": round(duration, 2)}


# Assigns a voice profile to a character, replacing any existing assignment
async def assign_voice_to_character(
    db: AsyncSession,
    character_id: int,
    voice_profile_id: int,
) -> dict:
    await db.execute(
        delete(CharacterVoiceAssignment).where(
            CharacterVoiceAssignment.character_id == character_id
        )
    )

    assignment = CharacterVoiceAssignment(
        character_id=character_id,
        voice_profile_id=voice_profile_id,
    )
    db.add(assignment)
    await db.flush()

    return {
        "character_id": character_id,
        "voice_profile_id": voice_profile_id,
    }


# Removes the voice profile assignment from a character
async def remove_voice_assignment(db: AsyncSession, character_id: int) -> bool:
    result = await db.execute(
        delete(CharacterVoiceAssignment).where(
            CharacterVoiceAssignment.character_id == character_id
        )
    )

    return result.rowcount > 0


# Returns character-to-voice-profile assignments, optionally filtered by fic
async def get_character_voice_assignments(
    db: AsyncSession,
    fic_id: int | None = None,
) -> list[dict]:
    if fic_id is not None:
        result = await db.execute(
            select(
                Character.id,
                Character.name,
                Character.gender,
                CharacterVoiceAssignment.voice_profile_id,
                VoiceProfile.name.label("voice_profile_name"),
            )
            .join(FicCharacter, FicCharacter.character_id == Character.id)
            .outerjoin(
                CharacterVoiceAssignment,
                CharacterVoiceAssignment.character_id == Character.id,
            )
            .outerjoin(
                VoiceProfile,
                VoiceProfile.id == CharacterVoiceAssignment.voice_profile_id,
            )
            .where(FicCharacter.fic_id == fic_id)
            .order_by(Character.name)
        )

        return [
            {
                "character_id": row.id,
                "character_name": row.name,
                "gender": row.gender,
                "voice_profile_id": row.voice_profile_id,
                "voice_profile_name": row.voice_profile_name,
            }
            for row in result.all()
        ]

    fic_count_subq = (
        select(
            FicCharacter.character_id,
            func.count(func.distinct(FicCharacter.fic_id)).label("fic_count"),
        )
        .group_by(FicCharacter.character_id)
        .subquery()
    )

    result = await db.execute(
        select(
            Character.id,
            Character.name,
            Character.gender,
            CharacterVoiceAssignment.voice_profile_id,
            VoiceProfile.name.label("voice_profile_name"),
            func.coalesce(fic_count_subq.c.fic_count, 0).label("fic_count"),
        )
        .outerjoin(fic_count_subq, fic_count_subq.c.character_id == Character.id)
        .outerjoin(
            CharacterVoiceAssignment,
            CharacterVoiceAssignment.character_id == Character.id,
        )
        .outerjoin(
            VoiceProfile,
            VoiceProfile.id == CharacterVoiceAssignment.voice_profile_id,
        )
        .order_by(Character.name)
    )

    return [
        {
            "character_id": row.id,
            "character_name": row.name,
            "gender": row.gender,
            "voice_profile_id": row.voice_profile_id,
            "voice_profile_name": row.voice_profile_name,
            "fic_count": row.fic_count,
        }
        for row in result.all()
    ]


# Returns the voice profile assigned to a specific character
async def get_voice_assignment_for_character(
    db: AsyncSession,
    character_id: int,
) -> dict | None:
    result = await db.execute(
        select(
            CharacterVoiceAssignment.character_id,
            CharacterVoiceAssignment.voice_profile_id,
            VoiceProfile.name.label("voice_profile_name"),
        )
        .join(
            VoiceProfile,
            VoiceProfile.id == CharacterVoiceAssignment.voice_profile_id,
        )
        .where(CharacterVoiceAssignment.character_id == character_id)
    )
    row = result.one_or_none()

    if row is None:
        return None

    return {
        "character_id": row.character_id,
        "voice_profile_id": row.voice_profile_id,
        "voice_profile_name": row.voice_profile_name,
    }
