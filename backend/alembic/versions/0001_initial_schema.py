"""calls and transcript segments

Revision ID: 0001
Revises:
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "calls",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("original_filename", sa.String(255)),
        sa.Column("storage_key", sa.String(255), nullable=False),
        sa.Column("content_type", sa.String(100)),
        sa.Column("is_sample", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("error", sa.Text()),
        sa.Column("duration_sec", sa.Float()),
        sa.Column("timing_estimated", sa.Boolean(), nullable=False),
        sa.Column("language", sa.String(16)),
        sa.Column("qa_score", sa.Float()),
        sa.Column("qa_grade", sa.String(20)),
        sa.Column("avg_sentiment", sa.Float()),
        sa.Column("start_sentiment", sa.Float()),
        sa.Column("end_sentiment", sa.Float()),
        sa.Column("outcome", sa.String(20)),
        sa.Column("summary", sa.Text()),
        sa.Column("keywords", sa.JSON()),
        sa.Column("qa_breakdown", sa.JSON()),
        sa.Column("moments", sa.JSON()),
    )
    op.create_index("ix_calls_created_at", "calls", ["created_at"])
    op.create_index("ix_calls_status", "calls", ["status"])
    op.create_table(
        "segments",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "call_id",
            sa.String(36),
            sa.ForeignKey("calls.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("idx", sa.Integer(), nullable=False),
        sa.Column("speaker", sa.String(20), nullable=False),
        sa.Column("start", sa.Float(), nullable=False),
        sa.Column("end", sa.Float(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("sentiment", sa.Float(), nullable=False),
        sa.Column("label", sa.String(10), nullable=False),
        sa.Column("trend", sa.Float()),
    )
    op.create_index("ix_segments_call_id", "segments", ["call_id"])


def downgrade() -> None:
    op.drop_table("segments")
    op.drop_table("calls")
