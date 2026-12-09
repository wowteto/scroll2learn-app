"""feed behavior signals and explainable user pulse

Revision ID: 0003_feed_pulse
Revises: 0002_rls
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_feed_pulse"
down_revision: Union[str, None] = "0002_rls"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PRIVATE_TABLES = ["feed_signals", "user_pulses"]
OWNER_EXPR = (
    "user_id = NULLIF(current_setting('app.user_id', true), '')::uuid "
    "OR current_setting('app.role', true) = 'admin'"
)


def upgrade() -> None:
    op.create_table(
        "feed_signals",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("post_id", sa.String(length=36), nullable=False),
        sa.Column("session_id", sa.String(length=64), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("visible_ms", sa.Integer(), nullable=False),
        sa.Column("max_ratio", sa.Float(), nullable=False),
        sa.Column("scroll_speed", sa.Float(), nullable=False),
        sa.Column("opened", sa.Boolean(), nullable=False),
        sa.Column("action", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["post_id"], ["posts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_feed_signals_user_time", "feed_signals", ["user_id", "created_at"])
    op.create_index("ix_feed_signals_post", "feed_signals", ["post_id"])

    op.create_table(
        "user_pulses",
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("focus_topic", sa.String(length=64), nullable=False),
        sa.Column("pace", sa.String(length=16), nullable=False),
        sa.Column("difficulty_target", sa.Integer(), nullable=False),
        sa.Column("signal_count", sa.Integer(), nullable=False),
        sa.Column("skip_count", sa.Integer(), nullable=False),
        sa.Column("deep_count", sa.Integer(), nullable=False),
        sa.Column("exploration", sa.Boolean(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("interests", sa.JSON(), nullable=False),
        sa.Column("type_affinity", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
    )

    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    for table in PRIVATE_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY {table}_owner_policy ON {table} "
            "AS PERMISSIVE FOR ALL TO PUBLIC "
            f"USING ({OWNER_EXPR}) WITH CHECK ({OWNER_EXPR})"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for table in PRIVATE_TABLES:
            op.execute(f"DROP POLICY IF EXISTS {table}_owner_policy ON {table}")
            op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    op.drop_index("ix_feed_signals_post", table_name="feed_signals")
    op.drop_index("ix_feed_signals_user_time", table_name="feed_signals")
    op.drop_table("user_pulses")
    op.drop_table("feed_signals")
