"""private imported-book posts and RLS

Revision ID: 0005_book_posts
Revises: 0004_persona_materials
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_book_posts"
down_revision: Union[str, None] = "0004_persona_materials"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OWNER_EXPR = (
    "visibility = 'public' "
    "OR user_id = NULLIF(current_setting('app.user_id', true), '')::uuid "
    "OR current_setting('app.role', true) = 'admin'"
)


def upgrade() -> None:
    with op.batch_alter_table("posts") as batch_op:
        batch_op.add_column(sa.Column("user_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("visibility", sa.String(length=16), nullable=False, server_default="public"))
        batch_op.add_column(sa.Column("material_id", sa.String(length=36), nullable=True))
        batch_op.create_foreign_key("fk_posts_user", "users", ["user_id"], ["id"], ondelete="CASCADE")
        batch_op.create_foreign_key(
            "fk_posts_material", "learning_materials", ["material_id"], ["id"], ondelete="CASCADE"
        )
        batch_op.create_index("ix_posts_visibility_user", ["visibility", "user_id"])

    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.execute("ALTER TABLE posts ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE posts FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY posts_visibility_policy ON posts "
        "AS PERMISSIVE FOR ALL TO PUBLIC "
        f"USING ({OWNER_EXPR}) WITH CHECK ({OWNER_EXPR})"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP POLICY IF EXISTS posts_visibility_policy ON posts")
        op.execute("ALTER TABLE posts NO FORCE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE posts DISABLE ROW LEVEL SECURITY")
    with op.batch_alter_table("posts") as batch_op:
        batch_op.drop_index("ix_posts_visibility_user")
        batch_op.drop_constraint("fk_posts_material", type_="foreignkey")
        batch_op.drop_constraint("fk_posts_user", type_="foreignkey")
        batch_op.drop_column("material_id")
        batch_op.drop_column("visibility")
        batch_op.drop_column("user_id")
