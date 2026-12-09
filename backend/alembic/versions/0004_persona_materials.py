"""persona memory, imported materials, active topic track

Revision ID: 0004_persona_materials
Revises: 0003_feed_pulse
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_persona_materials"
down_revision: Union[str, None] = "0003_feed_pulse"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PRIVATE_TABLES = ["persona_memories", "persona_relationships", "learning_materials", "material_lessons"]
OWNER_EXPR = (
    "user_id = NULLIF(current_setting('app.user_id', true), '')::uuid "
    "OR current_setting('app.role', true) = 'admin'"
)


def upgrade() -> None:
    with op.batch_alter_table("user_preferences") as batch_op:
        batch_op.add_column(sa.Column("active_topic", sa.String(length=64), nullable=True))

    op.create_table(
        "persona_memories",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("persona_id", sa.String(length=36), nullable=False),
        sa.Column("topics", sa.JSON(), nullable=False),
        sa.Column("recent_points", sa.JSON(), nullable=False),
        sa.Column("last_post_id", sa.String(length=36), nullable=True),
        sa.Column("interaction_count", sa.Integer(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["last_post_id"], ["posts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["persona_id"], ["ai_personas.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "persona_id", name="uq_persona_memory_user_persona"),
    )
    op.create_index("ix_persona_memories_user", "persona_memories", ["user_id"])

    op.create_table(
        "persona_relationships",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("persona_a_id", sa.String(length=36), nullable=False),
        sa.Column("persona_b_id", sa.String(length=36), nullable=False),
        sa.Column("interactions", sa.Integer(), nullable=False),
        sa.Column("affinity", sa.Integer(), nullable=False),
        sa.Column("last_topic", sa.String(length=64), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["persona_a_id"], ["ai_personas.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["persona_b_id"], ["ai_personas.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "persona_a_id", "persona_b_id", name="uq_persona_relationship"),
    )
    op.create_index("ix_persona_relationships_user", "persona_relationships", ["user_id"])

    op.create_table(
        "learning_materials",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("source_type", sa.String(length=16), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("char_count", sa.Integer(), nullable=False),
        sa.Column("lesson_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_materials_user_time", "learning_materials", ["user_id", "created_at"])

    op.create_table(
        "material_lessons",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("material_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["material_id"], ["learning_materials.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("material_id", "position", name="uq_material_lesson_position"),
    )
    op.create_index("ix_material_lessons_user", "material_lessons", ["user_id"])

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
    op.drop_index("ix_material_lessons_user", table_name="material_lessons")
    op.drop_table("material_lessons")
    op.drop_index("ix_materials_user_time", table_name="learning_materials")
    op.drop_table("learning_materials")
    op.drop_index("ix_persona_memories_user", table_name="persona_memories")
    op.drop_table("persona_memories")
    op.drop_index("ix_persona_relationships_user", table_name="persona_relationships")
    op.drop_table("persona_relationships")
    with op.batch_alter_table("user_preferences") as batch_op:
        batch_op.drop_column("active_topic")
