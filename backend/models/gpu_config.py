# Load libraries
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base


# Stores GPU worker connection settings and health status
class GPUMachineConfig(Base):
    __tablename__ = "gpu_machine_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mode: Mapped[str] = mapped_column(String(20), nullable=False, default="disabled")
    worker_url: Mapped[str | None] = mapped_column(Text)
    api_key: Mapped[str | None] = mapped_column(Text)
    last_health_check: Mapped[datetime | None] = mapped_column(DateTime)
    last_health_status: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime)


# Tracks queued audio generation jobs waiting for the GPU worker
class GPUJobQueue(Base):
    __tablename__ = "gpu_job_queue"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    audio_job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("audio_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    fic_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("fics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chapter_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="queued"
    )
    status_message: Mapped[str | None] = mapped_column(Text)
    paragraphs_total: Mapped[int | None] = mapped_column(Integer)
    paragraphs_completed: Mapped[int] = mapped_column(Integer, default=0)
    voice_profiles_needed: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
