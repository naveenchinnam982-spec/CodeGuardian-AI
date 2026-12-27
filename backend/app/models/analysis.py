import uuid
from datetime import datetime, timezone

from app.core.database import Base
from sqlalchemy import Column, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Analysis(Base):
    """Persisted code analysis record."""

    __tablename__ = "analyses"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    language = Column(String(32), nullable=False, index=True)
    filename = Column(String(255), nullable=False, default="untitled")
    analysis_mode = Column(String(48), nullable=False, default="complete", index=True)
    summary = Column(Text, nullable=False, default="")
    quality_score = Column(Integer, nullable=False, default=0)
    risk_level = Column(String(24), nullable=False, default="Unknown", index=True)
    total_issues = Column(Integer, nullable=False, default=0)
    bugs_count = Column(Integer, nullable=False, default=0)
    security_count = Column(Integer, nullable=False, default=0)
    critical_security_count = Column(Integer, nullable=False, default=0)
    performance_count = Column(Integer, nullable=False, default=0)
    quality_count = Column(Integer, nullable=False, default=0)
    source_type = Column(String(32), nullable=False, default="editor")  # editor | file | zip | github
    repository_url = Column(String(500), nullable=True)
    ai_used = Column(String(64), nullable=False, default="none")  # gemini model or none
    results_json = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    files = relationship(
        "AnalysisFile",
        back_populates="analysis",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    __table_args__ = (
        Index("ix_analyses_created_lang", "created_at", "language"),
    )


class AnalysisFile(Base):
    """Metadata (and optional source) for files included in an analysis."""

    __tablename__ = "analysis_files"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    analysis_id = Column(
        String(36),
        ForeignKey("analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    filename = Column(String(500), nullable=False)
    language = Column(String(32), nullable=False, default="Unknown")
    source_hash = Column(String(64), nullable=False)
    source_code = Column(Text, nullable=True)  # Only populated if user explicitly opts in
    size_bytes = Column(Integer, nullable=False, default=0)

    analysis = relationship("Analysis", back_populates="files")
