# Load libraries
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base


# Stores an enriched work discovered by the Archive Scanner
class ScannerDiscovery(Base):
    __tablename__ = "scanner_discoveries"
    __table_args__ = (
        UniqueConstraint("scanner_tag", "source_site", "source_id", name="uq_scanner_discovery"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scanner_tag: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    source_site: Mapped[str] = mapped_column(String(50), nullable=False)
    source_id: Mapped[str] = mapped_column(String(100), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str | None] = mapped_column(String(500))
    authors_json: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    word_count: Mapped[int | None] = mapped_column(Integer)
    chapter_count: Mapped[str | None] = mapped_column(String(20))
    is_complete: Mapped[bool | None] = mapped_column(Boolean)
    completion_status: Mapped[str | None] = mapped_column(String(20))
    rating: Mapped[str | None] = mapped_column(String(50))
    is_restricted: Mapped[bool] = mapped_column(Boolean, default=False)
    date_posted: Mapped[datetime | None] = mapped_column(DateTime)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    is_dismissed: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    archived_fic_id: Mapped[int | None] = mapped_column(Integer)
    enrichment_status: Mapped[str] = mapped_column(
        String(20), default="pending", index=True
    )
    enrichment_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime, onupdate=func.now()
    )


# Tracks the last-processed position per Scanner tag
class ScannerSyncState(Base):
    __tablename__ = "scanner_sync_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scanner_tag: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    last_seen_work_count: Mapped[int] = mapped_column(Integer, default=0)
    last_checked: Mapped[datetime | None] = mapped_column(DateTime)
