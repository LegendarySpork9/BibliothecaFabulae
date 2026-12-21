# Load libraries
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.models.base import Base


# Stores a voice profile with reference clip and XTTS inference parameters
class VoiceProfile(Base):
    __tablename__ = "voice_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    reference_clip_path: Mapped[str] = mapped_column(Text, nullable=False)
    clip_duration_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    source_type: Mapped[str] = mapped_column(String(20), nullable=False, default="upload")
    source_metadata: Mapped[str | None] = mapped_column(Text)
    temperature: Mapped[float] = mapped_column(Float, nullable=False, default=0.55)
    repetition_penalty: Mapped[float] = mapped_column(Float, nullable=False, default=5.0)
    top_k: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    top_p: Mapped[float] = mapped_column(Float, nullable=False, default=0.85)
    speed: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    gpt_cond_len: Mapped[int] = mapped_column(Integer, nullable=False, default=12)
    cleanup_voice: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime)

    clips: Mapped[list["VoiceProfileClip"]] = relationship(
        "VoiceProfileClip", back_populates="voice_profile",
        cascade="all, delete-orphan", order_by="VoiceProfileClip.clip_order",
    )


# Stores an individual reference audio clip belonging to a voice profile
class VoiceProfileClip(Base):
    __tablename__ = "voice_profile_clips"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    voice_profile_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("voice_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    clip_path: Mapped[str] = mapped_column(Text, nullable=False)
    clip_duration_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    clip_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    original_filename: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    voice_profile: Mapped["VoiceProfile"] = relationship("VoiceProfile", back_populates="clips")


# Maps alternative speaker names to canonical character records
class SpeakerNameAlias(Base):
    __tablename__ = "speaker_name_aliases"
    __table_args__ = (
        UniqueConstraint("speaker_name", name="uq_speaker_name_alias"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    speaker_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    character_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("characters.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )


# Stores word-level pronunciation substitutions for XTTS synthesis
class PronunciationOverride(Base):
    __tablename__ = "pronunciation_overrides"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    word: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    replacement: Mapped[str] = mapped_column(String(255), nullable=False)
    case_sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )


# Links a character to a voice profile for XTTS synthesis
class CharacterVoiceAssignment(Base):
    __tablename__ = "character_voice_assignments"
    __table_args__ = (
        UniqueConstraint("character_id", name="uq_character_voice_assignment"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    character_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("characters.id", ondelete="CASCADE"), nullable=False, index=True
    )
    voice_profile_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("voice_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
