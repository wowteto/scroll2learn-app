"""long-term memory tables

Revision ID: 0009_memory
Revises: 0008_email_codes
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0009_memory"
down_revision: Union[str, None] = "0008_email_codes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "memory_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("persona_id", sa.String(length=36), sa.ForeignKey("ai_personas.id", ondelete="SET NULL"), nullable=True),
        sa.Column("post_id", sa.String(length=36), sa.ForeignKey("posts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("kind", sa.String(length=16), nullable=False, server_default="chat"),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("detail", sa.JSON(), nullable=False),
        sa.Column("weight", sa.Float(), nullable=False, server_default="1"),
        sa.Column("embedding", sa.JSON(), nullable=False),
        sa.Column("embedding_model", sa.String(length=32), nullable=False, server_default="hash128"),
        sa.Column("source", sa.String(length=16), nullable=False, server_default="ai_reply"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_memory_events_user_time", "memory_events", ["user_id", "created_at"])
    op.create_index("ix_memory_events_user_kind", "memory_events", ["user_id", "kind"])

    op.create_table(
        "user_models",
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("traits", sa.JSON(), nullable=False),
        sa.Column("event_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("user_models")
    op.drop_index("ix_memory_events_user_kind", table_name="memory_events")
    op.drop_index("ix_memory_events_user_time", table_name="memory_events")
    op.drop_table("memory_events")
