import os
import tempfile

import pyotp
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.auth import create_access_token, hash_password
from backend.core.config import settings
from backend.core.encryption import encrypt
from backend.models.character import Character, FicCharacter
from backend.models.dialogue import DialogueAttribution
from backend.models.fic import Chapter, Fic
from backend.models.settings import Settings
from backend.models.user import User
from backend.models.voice_profile import (
    CharacterVoiceAssignment,
    SpeakerNameAlias,
    VoiceProfile,
)


async def _setup_auth(db: AsyncSession) -> str:
    totp_secret = pyotp.random_base32()
    user = User(
        username="testuser",
        password_hash=hash_password("TestPass123!"),
        totp_secret_encrypted=encrypt(totp_secret, settings.ENCRYPTION_KEY),
        totp_verified=True,
    )
    db.add(user)
    app_settings = Settings(id=1, storage_path="/tmp/test", setup_complete=True)
    db.add(app_settings)
    await db.flush()
    return create_access_token(user.id)


async def _setup_fic_with_characters(db: AsyncSession) -> tuple[Fic, Chapter, Character, Character]:
    fic = Fic(
        source_site="ao3",
        source_id="phase4_1",
        source_url="https://example.com/1",
        title="Phase 4 Test",
        import_method="manual_url",
    )
    db.add(fic)
    await db.flush()

    chapter = Chapter(fic_id=fic.id, chapter_number=1, title="Ch1", html_path="/tmp/ch.html")
    db.add(chapter)
    await db.flush()

    char_a = Character(name="Alice", source_site="ao3", gender="Female")
    char_b = Character(name="Bob", source_site="ao3", gender="Male")
    db.add_all([char_a, char_b])
    await db.flush()

    db.add(FicCharacter(fic_id=fic.id, character_id=char_a.id))
    db.add(FicCharacter(fic_id=fic.id, character_id=char_b.id))
    await db.flush()

    return fic, chapter, char_a, char_b


# --- GET /api/dialogue/characters/{fic_id}/voices ---


@pytest.mark.asyncio
async def test_get_fic_character_voices_empty(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    fic, _chapter, _char_a, _char_b = await _setup_fic_with_characters(db_session)
    await db_session.commit()

    resp = await client.get(
        f"/api/dialogue/characters/{fic.id}/voices",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    names = {d["character_name"] for d in data}
    assert names == {"Alice", "Bob"}
    assert all(d["voice_profile_id"] is None for d in data)


@pytest.mark.asyncio
async def test_get_fic_character_voices_with_assignment(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    fic, _chapter, char_a, _char_b = await _setup_fic_with_characters(db_session)

    profile = VoiceProfile(name="TestVoice", reference_clip_path="/tmp/clip.wav", clip_duration_seconds=5.0)
    db_session.add(profile)
    await db_session.flush()

    assignment = CharacterVoiceAssignment(character_id=char_a.id, voice_profile_id=profile.id)
    db_session.add(assignment)
    await db_session.commit()

    resp = await client.get(
        f"/api/dialogue/characters/{fic.id}/voices",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    data = resp.json()
    alice = next(d for d in data if d["character_name"] == "Alice")
    bob = next(d for d in data if d["character_name"] == "Bob")
    assert alice["voice_profile_id"] == profile.id
    assert alice["voice_profile_name"] == "TestVoice"
    assert bob["voice_profile_id"] is None


@pytest.mark.asyncio
async def test_get_fic_character_voices_unauthenticated(client: AsyncClient):
    resp = await client.get("/api/dialogue/characters/1/voices")
    assert resp.status_code == 403


# --- GET /api/dialogue/characters/all ---


@pytest.mark.asyncio
async def test_get_all_character_voices(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    _fic, _chapter, char_a, char_b = await _setup_fic_with_characters(db_session)
    await db_session.commit()

    resp = await client.get(
        "/api/dialogue/characters/all",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    assert all("fic_count" in d for d in data)


@pytest.mark.asyncio
async def test_get_all_character_voices_unauthenticated(client: AsyncClient):
    resp = await client.get("/api/dialogue/characters/all")
    assert resp.status_code == 403


# --- POST /api/dialogue/characters/{character_id}/voice ---


@pytest.mark.asyncio
async def test_assign_character_voice(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    _fic, _chapter, char_a, _char_b = await _setup_fic_with_characters(db_session)

    profile = VoiceProfile(name="AssignVoice", reference_clip_path="/tmp/clip.wav", clip_duration_seconds=5.0)
    db_session.add(profile)
    await db_session.flush()
    await db_session.commit()

    resp = await client.post(
        f"/api/dialogue/characters/{char_a.id}/voice",
        json={"voice_profile_id": profile.id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["character_id"] == char_a.id
    assert data["voice_profile_id"] == profile.id


@pytest.mark.asyncio
async def test_assign_character_voice_replaces_existing(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    _fic, _chapter, char_a, _char_b = await _setup_fic_with_characters(db_session)

    profile1 = VoiceProfile(name="Voice1", reference_clip_path="/tmp/clip1.wav", clip_duration_seconds=5.0)
    profile2 = VoiceProfile(name="Voice2", reference_clip_path="/tmp/clip2.wav", clip_duration_seconds=5.0)
    db_session.add_all([profile1, profile2])
    await db_session.flush()
    await db_session.commit()

    await client.post(
        f"/api/dialogue/characters/{char_a.id}/voice",
        json={"voice_profile_id": profile1.id},
        headers={"Authorization": f"Bearer {token}"},
    )

    resp = await client.post(
        f"/api/dialogue/characters/{char_a.id}/voice",
        json={"voice_profile_id": profile2.id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    assert resp.json()["voice_profile_id"] == profile2.id


@pytest.mark.asyncio
async def test_assign_character_voice_unauthenticated(client: AsyncClient):
    resp = await client.post(
        "/api/dialogue/characters/1/voice",
        json={"voice_profile_id": 1},
    )
    assert resp.status_code == 403


# --- DELETE /api/dialogue/characters/{character_id}/voice ---


@pytest.mark.asyncio
async def test_remove_character_voice(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    _fic, _chapter, char_a, _char_b = await _setup_fic_with_characters(db_session)

    profile = VoiceProfile(name="RemoveVoice", reference_clip_path="/tmp/clip.wav", clip_duration_seconds=5.0)
    db_session.add(profile)
    await db_session.flush()

    assignment = CharacterVoiceAssignment(character_id=char_a.id, voice_profile_id=profile.id)
    db_session.add(assignment)
    await db_session.commit()

    resp = await client.delete(
        f"/api/dialogue/characters/{char_a.id}/voice",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    assert resp.json()["removed"] is True


@pytest.mark.asyncio
async def test_remove_character_voice_not_found(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    _fic, _chapter, char_a, _char_b = await _setup_fic_with_characters(db_session)
    await db_session.commit()

    resp = await client.delete(
        f"/api/dialogue/characters/{char_a.id}/voice",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_remove_character_voice_unauthenticated(client: AsyncClient):
    resp = await client.delete("/api/dialogue/characters/1/voice")
    assert resp.status_code == 403


# --- GET /api/dialogue/unresolved-speakers/{chapter_id} ---


@pytest.mark.asyncio
async def test_unresolved_speakers_returns_unresolved(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    _fic, chapter, _char_a, _char_b = await _setup_fic_with_characters(db_session)

    db_session.add(DialogueAttribution(
        chapter_id=chapter.id, paragraph_index=0, segment_type="dialogue",
        speaker_name="Unknown Speaker", character_id=None,
    ))
    db_session.add(DialogueAttribution(
        chapter_id=chapter.id, paragraph_index=1, segment_type="dialogue",
        speaker_name="Another Speaker", character_id=None,
    ))
    await db_session.commit()

    resp = await client.get(
        f"/api/dialogue/unresolved-speakers/{chapter.id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    assert "Unknown Speaker" in data
    assert "Another Speaker" in data


@pytest.mark.asyncio
async def test_unresolved_speakers_excludes_resolved(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    _fic, chapter, char_a, _char_b = await _setup_fic_with_characters(db_session)

    db_session.add(DialogueAttribution(
        chapter_id=chapter.id, paragraph_index=0, segment_type="dialogue",
        speaker_name="Alice", character_id=char_a.id,
    ))
    db_session.add(DialogueAttribution(
        chapter_id=chapter.id, paragraph_index=1, segment_type="dialogue",
        speaker_name="Unresolved", character_id=None,
    ))
    await db_session.commit()

    resp = await client.get(
        f"/api/dialogue/unresolved-speakers/{chapter.id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert "Unresolved" in data
    assert "Alice" not in data


@pytest.mark.asyncio
async def test_unresolved_speakers_excludes_narration(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    _fic, chapter, _char_a, _char_b = await _setup_fic_with_characters(db_session)

    db_session.add(DialogueAttribution(
        chapter_id=chapter.id, paragraph_index=0, segment_type="narration",
        speaker_name="Narrator", character_id=None,
    ))
    await db_session.commit()

    resp = await client.get(
        f"/api/dialogue/unresolved-speakers/{chapter.id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_unresolved_speakers_deduplicates(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    _fic, chapter, _char_a, _char_b = await _setup_fic_with_characters(db_session)

    db_session.add(DialogueAttribution(
        chapter_id=chapter.id, paragraph_index=0, segment_type="dialogue",
        speaker_name="Alice", character_id=None,
    ))
    db_session.add(DialogueAttribution(
        chapter_id=chapter.id, paragraph_index=1, segment_type="dialogue",
        speaker_name="alice", character_id=None,
    ))
    await db_session.commit()

    resp = await client.get(
        f"/api/dialogue/unresolved-speakers/{chapter.id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1


@pytest.mark.asyncio
async def test_unresolved_speakers_empty_chapter(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    _fic, chapter, _char_a, _char_b = await _setup_fic_with_characters(db_session)
    await db_session.commit()

    resp = await client.get(
        f"/api/dialogue/unresolved-speakers/{chapter.id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_unresolved_speakers_unauthenticated(client: AsyncClient):
    resp = await client.get("/api/dialogue/unresolved-speakers/1")
    assert resp.status_code == 403


# --- POST /api/dialogue/speaker-aliases ---


@pytest.mark.asyncio
async def test_create_speaker_alias(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    _fic, _chapter, char_a, _char_b = await _setup_fic_with_characters(db_session)
    await db_session.commit()

    resp = await client.post(
        "/api/dialogue/speaker-aliases",
        json={"speaker_name": "Al", "character_id": char_a.id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["speaker_name"] == "Al"
    assert data["character_id"] == char_a.id


@pytest.mark.asyncio
async def test_create_speaker_alias_replaces_existing(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    _fic, _chapter, char_a, char_b = await _setup_fic_with_characters(db_session)
    await db_session.commit()

    await client.post(
        "/api/dialogue/speaker-aliases",
        json={"speaker_name": "Al", "character_id": char_a.id},
        headers={"Authorization": f"Bearer {token}"},
    )

    resp = await client.post(
        "/api/dialogue/speaker-aliases",
        json={"speaker_name": "Al", "character_id": char_b.id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    assert resp.json()["character_id"] == char_b.id


@pytest.mark.asyncio
async def test_create_speaker_alias_unauthenticated(client: AsyncClient):
    resp = await client.post(
        "/api/dialogue/speaker-aliases",
        json={"speaker_name": "Al", "character_id": 1},
    )
    assert resp.status_code == 403


# --- GET /api/dialogue/speaker-aliases ---


@pytest.mark.asyncio
async def test_list_speaker_aliases(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    _fic, _chapter, char_a, char_b = await _setup_fic_with_characters(db_session)

    db_session.add(SpeakerNameAlias(speaker_name="Al", character_id=char_a.id))
    db_session.add(SpeakerNameAlias(speaker_name="Bobby", character_id=char_b.id))
    await db_session.commit()

    resp = await client.get(
        "/api/dialogue/speaker-aliases",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    names = {d["speaker_name"] for d in data}
    assert names == {"Al", "Bobby"}
    assert all("character_name" in d for d in data)


@pytest.mark.asyncio
async def test_list_speaker_aliases_empty(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    await db_session.commit()

    resp = await client.get(
        "/api/dialogue/speaker-aliases",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_list_speaker_aliases_unauthenticated(client: AsyncClient):
    resp = await client.get("/api/dialogue/speaker-aliases")
    assert resp.status_code == 403


# --- DELETE /api/dialogue/speaker-aliases/{alias_id} ---


@pytest.mark.asyncio
async def test_delete_speaker_alias(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    _fic, _chapter, char_a, _char_b = await _setup_fic_with_characters(db_session)

    alias = SpeakerNameAlias(speaker_name="Al", character_id=char_a.id)
    db_session.add(alias)
    await db_session.flush()
    await db_session.commit()

    resp = await client.delete(
        f"/api/dialogue/speaker-aliases/{alias.id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    assert resp.json()["deleted"] is True


@pytest.mark.asyncio
async def test_delete_speaker_alias_not_found(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    await db_session.commit()

    resp = await client.delete(
        "/api/dialogue/speaker-aliases/99999",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_speaker_alias_unauthenticated(client: AsyncClient):
    resp = await client.delete("/api/dialogue/speaker-aliases/1")
    assert resp.status_code == 403
