"""source health verification and content reports

Revision ID: 0006_source_grounding
Revises: 0005_book_posts
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0006_source_grounding"
down_revision: Union[str, None] = "0005_book_posts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OWNER_EXPR = (
    "user_id = NULLIF(current_setting('app.user_id', true), '')::uuid "
    "OR current_setting('app.role', true) = 'admin'"
)


def upgrade() -> None:
    with op.batch_alter_table("posts") as batch_op:
        batch_op.add_column(sa.Column("report_count", sa.Integer(), nullable=False, server_default="0"))
    with op.batch_alter_table("post_sources") as batch_op:
        batch_op.add_column(sa.Column("domain", sa.String(length=200), nullable=False, server_default=""))
        batch_op.add_column(
            sa.Column("verification_status", sa.String(length=16), nullable=False, server_default="unverified")
        )
        batch_op.add_column(sa.Column("http_status", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("verification_error", sa.Text(), nullable=False, server_default=""))

    op.create_table(
        "content_reports",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("post_id", sa.String(length=36), nullable=False),
        sa.Column("reason", sa.String(length=24), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["post_id"], ["posts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_content_reports_post", "content_reports", ["post_id"])
    op.create_index("ix_content_reports_user_time", "content_reports", ["user_id", "created_at"])

    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.execute("ALTER TABLE content_reports ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE content_reports FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY content_reports_owner_policy ON content_reports "
        "AS PERMISSIVE FOR ALL TO PUBLIC "
        f"USING ({OWNER_EXPR}) WITH CHECK ({OWNER_EXPR})"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP POLICY IF EXISTS content_reports_owner_policy ON content_reports")
        op.execute("ALTER TABLE content_reports NO FORCE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE content_reports DISABLE ROW LEVEL SECURITY")
    op.drop_index("ix_content_reports_user_time", table_name="content_reports")
    op.drop_index("ix_content_reports_post", table_name="content_reports")
    op.drop_table("content_reports")
    with op.batch_alter_table("posts") as batch_op:
        batch_op.drop_column("report_count")
    with op.batch_alter_table("post_sources") as batch_op:
        batch_op.drop_column("verification_error")
        batch_op.drop_column("verified_at")
        batch_op.drop_column("http_status")
        batch_op.drop_column("verification_status")
        batch_op.drop_column("domain")
