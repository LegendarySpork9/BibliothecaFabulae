from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base


class DialogueAttribution(Base):
    __tablename__ = "dialogue_attributions"
    __table_args__ = (
        UniqueConstraint("chapter_id", "paragraph_index", name="uq_dialogue_chapter_paragraph"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chapter_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False, index=True
    )
    paragraph_index: Mapped[int] = mapped_column(Integer, nullable=False)
    segment_type: Mapped[str] = mapped_column(String(20), nullable=False)
    speaker_name: Mapped[str | None] = mapped_column(String(255))
    character_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("characters.id", ondelete="SET NULL")
    )
    is_manual_edit: Mapped[bool] = mapped_column(Boolean, default=False)


class ChapterNlpStatus(Base):
    __tablename__ = "chapter_nlp_status"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chapter_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending"
    )
    engine: Mapped[str] = mapped_column(
        String(30), nullable=False, default="heuristic"
    )
    error_message: Mapped[str | None] = mapped_column(Text)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )


class GenderedVoiceConfig(Base):
    __tablename__ = "gendered_voice_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fic_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("fics.id", ondelete="CASCADE"), unique=True, index=True
    )
    narrator_voice: Mapped[str] = mapped_column(String(100), nullable=False)
    male_voice: Mapped[str] = mapped_column(String(100), nullable=False)
    female_voice: Mapped[str] = mapped_column(String(100), nullable=False)
    unknown_voice: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime)
