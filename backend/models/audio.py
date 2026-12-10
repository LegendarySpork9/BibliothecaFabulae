from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base


class AudioJob(Base):
    __tablename__ = "audio_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fic_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("fics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chapter_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False
    )
    audio_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="basic"
    )
    voice_short_name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="queued"
    )
    status_message: Mapped[str | None] = mapped_column(Text)
    total_paragraphs: Mapped[int | None] = mapped_column(Integer)
    completed_paragraphs: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)


class AudioCache(Base):
    __tablename__ = "audio_cache"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fic_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("fics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chapter_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("chapters.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    audio_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="basic"
    )
    voice_short_name: Mapped[str] = mapped_column(String(100), nullable=False)
    paragraph_count: Mapped[int] = mapped_column(Integer, nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    directory_path: Mapped[str] = mapped_column(Text, nullable=False)
    is_favourite_fic: Mapped[bool] = mapped_column(Boolean, default=False)
    voice_config_hash: Mapped[str | None] = mapped_column(String(64))
    last_listened: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )


class AudioStorageConfig(Base):
    __tablename__ = "audio_storage_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    max_budget_mb: Mapped[int] = mapped_column(Integer, default=5000)
    cache_ttl_days: Mapped[int] = mapped_column(Integer, default=7)
    favourite_retention_permanent: Mapped[bool] = mapped_column(Boolean, default=True)
