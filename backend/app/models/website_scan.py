import uuid
from datetime import datetime, timezone

from app.core.database import Base
from sqlalchemy import Column, DateTime, Integer, String, Text


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class WebsiteScan(Base):
    """Persisted passive website scan record with live progress tracking."""

    __tablename__ = "website_scans"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    url = Column(String(2048), nullable=False, index=True)
    status = Column(String(24), nullable=False, default="queued", index=True)  # queued|running|completed|failed
    progress = Column(Integer, nullable=False, default=0)
    current_step = Column(String(255), nullable=False, default="Queued")
    pages_scanned = Column(Integer, nullable=False, default=0)
    response_time_ms = Column(Integer, nullable=False, default=0)
    critical_count = Column(Integer, nullable=False, default=0)
    high_count = Column(Integer, nullable=False, default=0)
    medium_count = Column(Integer, nullable=False, default=0)
    low_count = Column(Integer, nullable=False, default=0)
    info_count = Column(Integer, nullable=False, default=0)
    results_json = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
