import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.audio import AudioJob
from backend.models.character import Character, FicCharacter
from backend.models.fic import Chapter, Fic
from backend.models.gpu_config import GPUJobQueue, GPUMachineConfig
from backend.models.voice_profile import (
    CharacterVoiceAssignment,
    PronunciationOverride,
    SpeakerNameAlias,
    VoiceProfile,
    VoiceProfileClip,
)


async def _make_fic(db: AsyncSession) -> Fic:
    fic = Fic(
        source_site="ao3",
        source_id="model_test_1",
        source_url="https://example.com/model_test_1",
        title="Model Test Fic",
        import_method="manual_url",
    )
    db.add(fic)
    await db.flush()
    return fic


async def _make_chapter(db: AsyncSession, fic_id: int) -> Chapter:
    chapter = Chapter(fic_id=fic_id, chapter_number=1, title="Ch1")
    db.add(chapter)
    await db.flush()
    return chapter


async def _make_voice_profile(db: AsyncSession) -> VoiceProfile:
    profile = VoiceProfile(
        name="Test Voice",
        reference_clip_path="/clips/test.wav",
        clip_duration_seconds=6.5,
        source_type="upload",
    )
    db.add(profile)
    await db.flush()
    return profile


# --- GPUMachineConfig ---


@pytest.mark.asyncio
async def test_gpu_machine_config_defaults(db_session: AsyncSession):
    config = GPUMachineConfig(id=1)
    db_session.add(config)
    await db_session.flush()

    result = await db_session.execute(
        select(GPUMachineConfig).where(GPUMachineConfig.id == 1)
    )
    row = result.scalar_one()

    assert row.mode == "disabled"
    assert row.worker_url is None
    assert row.api_key is None
    assert row.last_health_check is None
    assert row.last_health_status is None


# --- GPUJobQueue ---


@pytest.mark.asyncio
async def test_gpu_job_queue_creation(db_session: AsyncSession):
    fic = await _make_fic(db_session)
    chapter = await _make_chapter(db_session, fic.id)
    audio_job = AudioJob(
        fic_id=fic.id,
        chapter_id=chapter.id,
        voice_short_name="en-US-JennyNeural",
        status="queued",
    )
    db_session.add(audio_job)
    await db_session.flush()

    entry = GPUJobQueue(
        audio_job_id=audio_job.id,
        fic_id=fic.id,
        chapter_id=chapter.id,
        status="queued",
        voice_profiles_needed='[1, 2]',
    )
    db_session.add(entry)
    await db_session.flush()

    result = await db_session.execute(
        select(GPUJobQueue).where(GPUJobQueue.id == entry.id)
    )
    row = result.scalar_one()

    assert row.audio_job_id == audio_job.id
    assert row.fic_id == fic.id
    assert row.status == "queued"
    assert row.paragraphs_completed == 0


# --- VoiceProfile ---


@pytest.mark.asyncio
async def test_voice_profile_creation(db_session: AsyncSession):
    profile = VoiceProfile(
        name="Kara",
        reference_clip_path="/clips/kara.wav",
        clip_duration_seconds=8.2,
        source_type="upload",
        temperature=0.6,
        repetition_penalty=5.0,
        top_k=50,
        top_p=0.85,
        speed=1.0,
        gpt_cond_len=12,
        cleanup_voice=True,
        seed=42,
    )
    db_session.add(profile)
    await db_session.flush()

    result = await db_session.execute(
        select(VoiceProfile).where(VoiceProfile.id == profile.id)
    )
    row = result.scalar_one()

    assert row.name == "Kara"
    assert row.temperature == 0.6
    assert row.cleanup_voice is True
    assert row.seed == 42


# --- VoiceProfileClip ---


@pytest.mark.asyncio
async def test_voice_profile_clip_linked_to_profile(db_session: AsyncSession):
    profile = await _make_voice_profile(db_session)

    clip = VoiceProfileClip(
        voice_profile_id=profile.id,
        clip_path="/clips/test_clip.wav",
        clip_duration_seconds=3.5,
        clip_order=0,
        original_filename="test_clip.wav",
    )
    db_session.add(clip)
    await db_session.flush()

    result = await db_session.execute(
        select(VoiceProfileClip).where(VoiceProfileClip.voice_profile_id == profile.id)
    )
    row = result.scalar_one()

    assert row.clip_path == "/clips/test_clip.wav"
    assert row.clip_order == 0
    assert row.original_filename == "test_clip.wav"


# --- CharacterVoiceAssignment ---


@pytest.mark.asyncio
async def test_character_voice_assignment_creation(db_session: AsyncSession):
    fic = await _make_fic(db_session)
    character = Character(name="Kara", source_site="ao3")
    db_session.add(character)
    await db_session.flush()

    FicCharacter(fic_id=fic.id, character_id=character.id, is_pov=True)

    profile = await _make_voice_profile(db_session)

    assignment = CharacterVoiceAssignment(
        character_id=character.id,
        voice_profile_id=profile.id,
    )
    db_session.add(assignment)
    await db_session.flush()

    result = await db_session.execute(
        select(CharacterVoiceAssignment).where(
            CharacterVoiceAssignment.character_id == character.id
        )
    )
    row = result.scalar_one()

    assert row.voice_profile_id == profile.id


@pytest.mark.asyncio
async def test_character_voice_assignment_unique_constraint(db_session: AsyncSession):
    character = Character(name="Kara", source_site="ao3")
    db_session.add(character)
    await db_session.flush()

    profile1 = await _make_voice_profile(db_session)
    profile2 = VoiceProfile(
        name="Alt Voice",
        reference_clip_path="/clips/alt.wav",
        clip_duration_seconds=5.0,
        source_type="upload",
    )
    db_session.add(profile2)
    await db_session.flush()

    a1 = CharacterVoiceAssignment(
        character_id=character.id, voice_profile_id=profile1.id
    )
    db_session.add(a1)
    await db_session.flush()

    a2 = CharacterVoiceAssignment(
        character_id=character.id, voice_profile_id=profile2.id
    )
    db_session.add(a2)

    with pytest.raises(Exception):
        await db_session.flush()

    await db_session.rollback()


# --- SpeakerNameAlias ---


@pytest.mark.asyncio
async def test_speaker_name_alias_creation(db_session: AsyncSession):
    character = Character(name="Kara", source_site="ao3")
    db_session.add(character)
    await db_session.flush()

    alias = SpeakerNameAlias(
        speaker_name="Commander Kara",
        character_id=character.id,
    )
    db_session.add(alias)
    await db_session.flush()

    result = await db_session.execute(
        select(SpeakerNameAlias).where(
            SpeakerNameAlias.character_id == character.id
        )
    )
    row = result.scalar_one()

    assert row.speaker_name == "Commander Kara"


# --- PronunciationOverride ---


@pytest.mark.asyncio
async def test_pronunciation_override_creation(db_session: AsyncSession):
    override = PronunciationOverride(
        word="Zethara",
        replacement="zeh-THAH-rah",
        case_sensitive=True,
    )
    db_session.add(override)
    await db_session.flush()

    result = await db_session.execute(
        select(PronunciationOverride).where(PronunciationOverride.word == "Zethara")
    )
    row = result.scalar_one()

    assert row.replacement == "zeh-THAH-rah"
    assert row.case_sensitive is True


@pytest.mark.asyncio
async def test_pronunciation_override_unique_word(db_session: AsyncSession):
    o1 = PronunciationOverride(word="Luminae", replacement="loo-MIN-ay")
    db_session.add(o1)
    await db_session.flush()

    o2 = PronunciationOverride(word="Luminae", replacement="LUM-in-ay")
    db_session.add(o2)

    with pytest.raises(Exception):
        await db_session.flush()

    await db_session.rollback()


# --- Cascade deletes ---


@pytest.mark.asyncio
async def test_delete_voice_profile_cascades_to_clips(db_session: AsyncSession):
    profile = await _make_voice_profile(db_session)

    clip1 = VoiceProfileClip(
        voice_profile_id=profile.id,
        clip_path="/clips/c1.wav",
        clip_duration_seconds=2.0,
        clip_order=0,
    )
    clip2 = VoiceProfileClip(
        voice_profile_id=profile.id,
        clip_path="/clips/c2.wav",
        clip_duration_seconds=3.0,
        clip_order=1,
    )
    db_session.add_all([clip1, clip2])
    await db_session.flush()

    await db_session.delete(profile)
    await db_session.flush()

    result = await db_session.execute(
        select(VoiceProfileClip).where(
            VoiceProfileClip.voice_profile_id == profile.id
        )
    )
    remaining = result.scalars().all()

    assert len(remaining) == 0
