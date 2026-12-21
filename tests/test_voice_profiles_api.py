import io
import struct
import tempfile

import pyotp
import pytest
import soundfile as sf
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

try:
    sf.read(io.BytesIO(b"RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00\x22\x56\x00\x00\x44\xac\x00\x00\x02\x00\x10\x00data\x00\x00\x00\x00"))
    _sf_available = True
except Exception:
    _sf_available = False

pytestmark = pytest.mark.skipif(
    not _sf_available,
    reason="soundfile not functional (missing libsndfile)",
)

from backend.core.auth import create_access_token, hash_password
from backend.core.config import settings
from backend.core.encryption import encrypt
from backend.models.settings import Settings as SettingsModel
from backend.models.user import User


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


async def _setup(db: AsyncSession, storage_path: str) -> dict[str, str]:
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

    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


# --- POST /api/voice-profiles/upload ---


@pytest.mark.asyncio
async def test_upload_requires_auth(client: AsyncClient):
    wav = _make_wav()
    resp = await client.post(
        "/api/voice-profiles/upload",
        files={"file": ("test.wav", wav, "audio/wav")},
        data={"name": "Test Profile"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_upload_creates_profile(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        wav = _make_wav()
        resp = await client.post(
            "/api/voice-profiles/upload",
            files={"file": ("test.wav", wav, "audio/wav")},
            data={"name": "Test Profile"},
            headers=headers,
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Test Profile"
    assert data["id"] is not None
    assert data["clip_count"] == 1


# --- GET /api/voice-profiles ---


@pytest.mark.asyncio
async def test_list_profiles_requires_auth(client: AsyncClient):
    resp = await client.get("/api/voice-profiles")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_list_profiles_returns_list(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        wav = _make_wav()
        await client.post(
            "/api/voice-profiles/upload",
            files={"file": ("a.wav", wav, "audio/wav")},
            data={"name": "Profile A"},
            headers=headers,
        )

        resp = await client.get("/api/voice-profiles", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["name"] == "Profile A"


# --- GET /api/voice-profiles/{id} ---


@pytest.mark.asyncio
async def test_get_profile_requires_auth(client: AsyncClient):
    resp = await client.get("/api/voice-profiles/1")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_get_profile_returns_profile(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        wav = _make_wav()
        create_resp = await client.post(
            "/api/voice-profiles/upload",
            files={"file": ("test.wav", wav, "audio/wav")},
            data={"name": "Single Profile"},
            headers=headers,
        )
        profile_id = create_resp.json()["id"]

        resp = await client.get(f"/api/voice-profiles/{profile_id}", headers=headers)

    assert resp.status_code == 200
    assert resp.json()["name"] == "Single Profile"


@pytest.mark.asyncio
async def test_get_profile_404_missing(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        resp = await client.get("/api/voice-profiles/99999", headers=headers)

    assert resp.status_code == 404


# --- PATCH /api/voice-profiles/{id} ---


@pytest.mark.asyncio
async def test_update_profile_requires_auth(client: AsyncClient):
    resp = await client.patch("/api/voice-profiles/1", json={"name": "New"})
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_update_profile_name_and_temperature(
    client: AsyncClient, db_session: AsyncSession
):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        wav = _make_wav()
        create_resp = await client.post(
            "/api/voice-profiles/upload",
            files={"file": ("test.wav", wav, "audio/wav")},
            data={"name": "Old Name"},
            headers=headers,
        )
        profile_id = create_resp.json()["id"]

        resp = await client.patch(
            f"/api/voice-profiles/{profile_id}",
            json={"name": "New Name", "temperature": 0.7},
            headers=headers,
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "New Name"
    assert data["temperature"] == 0.7


# --- DELETE /api/voice-profiles/{id} ---


@pytest.mark.asyncio
async def test_delete_profile_requires_auth(client: AsyncClient):
    resp = await client.delete("/api/voice-profiles/1")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_delete_profile(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        wav = _make_wav()
        create_resp = await client.post(
            "/api/voice-profiles/upload",
            files={"file": ("test.wav", wav, "audio/wav")},
            data={"name": "To Delete"},
            headers=headers,
        )
        profile_id = create_resp.json()["id"]

        resp = await client.delete(
            f"/api/voice-profiles/{profile_id}", headers=headers
        )

    assert resp.status_code == 200
    assert resp.json()["deleted"] is True


# --- POST /api/voice-profiles/validate-clip ---


@pytest.mark.asyncio
async def test_validate_clip_requires_auth(client: AsyncClient):
    wav = _make_wav()
    resp = await client.post(
        "/api/voice-profiles/validate-clip",
        files={"file": ("test.wav", wav, "audio/wav")},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_validate_clip_valid(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        wav = _make_wav(duration=5.0)
        resp = await client.post(
            "/api/voice-profiles/validate-clip",
            files={"file": ("test.wav", wav, "audio/wav")},
            headers=headers,
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["valid"] is True
    assert data["duration_seconds"] == 5.0


# --- POST /api/voice-profiles/{id}/clips ---


@pytest.mark.asyncio
async def test_add_clip_requires_auth(client: AsyncClient):
    wav = _make_wav()
    resp = await client.post(
        "/api/voice-profiles/1/clips",
        files={"file": ("clip.wav", wav, "audio/wav")},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_add_clip_to_profile(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        wav = _make_wav()
        create_resp = await client.post(
            "/api/voice-profiles/upload",
            files={"file": ("first.wav", wav, "audio/wav")},
            data={"name": "Multi Clip"},
            headers=headers,
        )
        profile_id = create_resp.json()["id"]

        wav2 = _make_wav(duration=3.0)
        resp = await client.post(
            f"/api/voice-profiles/{profile_id}/clips",
            files={"file": ("second.wav", wav2, "audio/wav")},
            headers=headers,
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["clip_count"] == 2


# --- DELETE /api/voice-profiles/{id}/clips/{clip_id} ---


@pytest.mark.asyncio
async def test_remove_clip_requires_auth(client: AsyncClient):
    resp = await client.delete("/api/voice-profiles/1/clips/1")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_remove_clip_from_profile(client: AsyncClient, db_session: AsyncSession):
    with tempfile.TemporaryDirectory() as tmp:
        headers = await _setup(db_session, tmp)
        await db_session.commit()

        wav = _make_wav()
        create_resp = await client.post(
            "/api/voice-profiles/upload",
            files={"file": ("first.wav", wav, "audio/wav")},
            data={"name": "Clip Removal"},
            headers=headers,
        )
        profile_id = create_resp.json()["id"]

        wav2 = _make_wav(duration=3.0)
        add_resp = await client.post(
            f"/api/voice-profiles/{profile_id}/clips",
            files={"file": ("second.wav", wav2, "audio/wav")},
            headers=headers,
        )
        clip_id = add_resp.json()["clips"][-1]["id"]

        resp = await client.delete(
            f"/api/voice-profiles/{profile_id}/clips/{clip_id}",
            headers=headers,
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["clip_count"] == 1
