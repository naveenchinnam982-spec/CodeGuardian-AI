"""Initial analyses and analysis_files tables

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-27
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "analyses",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("analysis_mode", sa.String(length=48), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("quality_score", sa.Integer(), nullable=False),
        sa.Column("risk_level", sa.String(length=24), nullable=False),
        sa.Column("total_issues", sa.Integer(), nullable=False),
        sa.Column("bugs_count", sa.Integer(), nullable=False),
        sa.Column("security_count", sa.Integer(), nullable=False),
        sa.Column("critical_security_count", sa.Integer(), nullable=False),
        sa.Column("performance_count", sa.Integer(), nullable=False),
        sa.Column("quality_count", sa.Integer(), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("repository_url", sa.String(length=500), nullable=True),
        sa.Column("ai_used", sa.String(length=64), nullable=False),
        sa.Column("results_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_analyses_language", "analyses", ["language"])
    op.create_index("ix_analyses_analysis_mode", "analyses", ["analysis_mode"])
    op.create_index("ix_analyses_risk_level", "analyses", ["risk_level"])
    op.create_index("ix_analyses_created_at", "analyses", ["created_at"])
    op.create_index("ix_analyses_created_lang", "analyses", ["created_at", "language"])

    op.create_table(
        "analysis_files",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("analysis_id", sa.String(length=36), nullable=False),
        sa.Column("filename", sa.String(length=500), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("source_hash", sa.String(length=64), nullable=False),
        sa.Column("source_code", sa.Text(), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["analysis_id"], ["analyses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_analysis_files_analysis_id", "analysis_files", ["analysis_id"])


def downgrade() -> None:
    op.drop_index("ix_analysis_files_analysis_id", table_name="analysis_files")
    op.drop_table("analysis_files")
    op.drop_index("ix_analyses_created_lang", table_name="analyses")
    op.drop_index("ix_analyses_created_at", table_name="analyses")
    op.drop_index("ix_analyses_risk_level", table_name="analyses")
    op.drop_index("ix_analyses_analysis_mode", table_name="analyses")
    op.drop_index("ix_analyses_language", table_name="analyses")
    op.drop_table("analyses")
