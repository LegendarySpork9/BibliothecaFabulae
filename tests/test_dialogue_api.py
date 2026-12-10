import os
import tempfile

import pyotp
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import settings
from backend.core.encryption import encrypt
from backend.models.character import Character, FicCharacter
from backend.models.dialogue import ChapterNlpStatus, DialogueAttribution
from backend.models.fic import Chapter, Fic
from backend.models.settings import Settings
from backend.models.user import User
from backend.core.auth import create_access_token, hash_password


async def _setup_auth(db: AsyncSession) -> str:
    totp_secret = pyotp.random_base32()
    user = User(
        username="testuser",
        password_hash=hash_password("TestPass123!"),
        totp_secret_encrypted=encrypt(totp_secret, settings.ENCRYPTION_KEY),
        totp_verified=True,
    )
    db.add(user)
    await db.flush()
    return create_access_token(user.id)


async def _setup_fic(db: AsyncSession) -> tuple[Fic, Chapter]:
    settings = Settings(id=1, storage_path=tempfile.mkdtemp(), setup_complete=True)
    db.add(settings)
    await db.flush()

    fic = Fic(
        source_site="ao3", source_id="api_1",
        source_url="https://example.com/1", title="API Test",
        import_method="manual_url",
    )
    db.add(fic)
    await db.flush()

    html_dir = os.path.join(settings.storage_path, "fics_html", "ao3", "api_1")
    os.makedirs(html_dir, exist_ok=True)
    html_path = os.path.join(html_dir, "chapter_001.html")
    with open(html_path, "w") as f:
        f.write("""<html><body>
<p>The morning was quiet.</p>
<p>"Hello," said Clark.</p>
<p>She smiled back.</p>
</body></html>""")

    chapter = Chapter(fic_id=fic.id, chapter_number=1, title="Ch1", html_path=html_path)
    db.add(chapter)
    await db.flush()

    clark = Character(name="Clark Kent", source_site="ao3", gender="Male")
    db.add(clark)
    await db.flush()
    db.add(FicCharacter(fic_id=fic.id, character_id=clark.id))
    await db.flush()

    return fic, chapter


# --- POST /api/dialogue/process/{chapter_id} ---


@pytest.mark.asyncio
async def test_process_chapter(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    fic, chapter = await _setup_fic(db_session)

    response = await client.post(
        f"/api/dialogue/process/{chapter.id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "complete"
    assert data["paragraph_count"] == 3


@pytest.mark.asyncio
async def test_process_chapter_unauthenticated(client: AsyncClient):
    response = await client.post("/api/dialogue/process/1")
    assert response.status_code == 403


# --- GET /api/dialogue/attributions/{chapter_id} ---


@pytest.mark.asyncio
async def test_get_attributions(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    fic, chapter = await _setup_fic(db_session)

    await client.post(
        f"/api/dialogue/process/{chapter.id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    response = await client.get(
        f"/api/dialogue/attributions/{chapter.id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 3
    assert all("segment_type" in a for a in data)
    assert all("paragraph_index" in a for a in data)


# --- PATCH /api/dialogue/attributions/{chapter_id}/{paragraph_index} ---


@pytest.mark.asyncio
async def test_update_single_attribution(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    fic, chapter = await _setup_fic(db_session)

    await client.post(
        f"/api/dialogue/process/{chapter.id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    response = await client.patch(
        f"/api/dialogue/attributions/{chapter.id}/0",
        json={"segment_type": "female_dialogue", "speaker_name": "Martha"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["segment_type"] == "female_dialogue"
    assert data["is_manual_edit"] is True


# --- PATCH /api/dialogue/attributions/{chapter_id} (bulk) ---


@pytest.mark.asyncio
async def test_bulk_update_attributions(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    fic, chapter = await _setup_fic(db_session)

    await client.post(
        f"/api/dialogue/process/{chapter.id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    response = await client.patch(
        f"/api/dialogue/attributions/{chapter.id}",
        json={"updates": [
            {"paragraph_index": 0, "segment_type": "male_dialogue"},
            {"paragraph_index": 1, "segment_type": "narration"},
        ]},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["updated"] == 2


# --- GET /api/dialogue/status/{chapter_id} ---


@pytest.mark.asyncio
async def test_get_status_pending(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    response = await client.get(
        "/api/dialogue/status/99999",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "pending"


@pytest.mark.asyncio
async def test_get_status_after_processing(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    fic, chapter = await _setup_fic(db_session)

    await client.post(
        f"/api/dialogue/process/{chapter.id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    response = await client.get(
        f"/api/dialogue/status/{chapter.id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "complete"


# --- GET/PATCH /api/audio/voice-config ---


@pytest.mark.asyncio
async def test_get_global_voice_config(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    response = await client.get(
        "/api/audio/voice-config",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert "narrator_voice" in data
    assert "male_voice" in data
    assert "female_voice" in data


@pytest.mark.asyncio
async def test_update_global_voice_config(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    response = await client.patch(
        "/api/audio/voice-config",
        json={"narrator_voice": "en-GB-RyanNeural"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["narrator_voice"] == "en-GB-RyanNeural"


@pytest.mark.asyncio
async def test_get_fic_voice_config(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    fic, _ = await _setup_fic(db_session)

    response = await client.get(
        f"/api/audio/voice-config/{fic.id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200


@pytest.mark.asyncio
async def test_update_fic_voice_config(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    fic, _ = await _setup_fic(db_session)

    response = await client.patch(
        f"/api/audio/voice-config/{fic.id}",
        json={"male_voice": "en-GB-ThomasNeural"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["male_voice"] == "en-GB-ThomasNeural"


# --- PATCH /api/fics/characters/{character_id} ---


@pytest.mark.asyncio
async def test_update_character_gender(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    fic, _ = await _setup_fic(db_session)

    from sqlalchemy import select
    result = await db_session.execute(select(Character).limit(1))
    char = result.scalar_one()

    response = await client.patch(
        f"/api/fics/characters/{char.id}",
        json={"gender": "Male"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["gender"] == "Male"


@pytest.mark.asyncio
async def test_update_character_gender_null(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)
    fic, _ = await _setup_fic(db_session)

    from sqlalchemy import select
    result = await db_session.execute(select(Character).limit(1))
    char = result.scalar_one()

    response = await client.patch(
        f"/api/fics/characters/{char.id}",
        json={"gender": None},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["gender"] is None


@pytest.mark.asyncio
async def test_update_character_gender_not_found(client: AsyncClient, db_session: AsyncSession):
    token = await _setup_auth(db_session)

    response = await client.patch(
        "/api/fics/characters/99999",
        json={"gender": "Male"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404
