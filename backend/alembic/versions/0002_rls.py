"""row level security for private user data

Only PostgreSQL enforces RLS. SQLite (local development) relies on the
application-layer `user_id` filters plus the isolation tests.
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "0002_rls"
down_revision: Union[str, None] = "0242a181b604"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PRIVATE_TABLES = [
    "user_profiles",
    "user_preferences",
    "user_mastery",
    "learning_events",
    "feed_impressions",
    "notifications",
    "ai_generation_logs",
    "quiz_attempts",
]

OWNER_EXPR = (
    "user_id = NULLIF(current_setting('app.user_id', true), '')::uuid "
    "OR current_setting('app.role', true) = 'admin'"
)


def upgrade() -> None:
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
    if bind.dialect.name != "postgresql":
        return
    for table in PRIVATE_TABLES:
        op.execute(f"DROP POLICY IF EXISTS {table}_owner_policy ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
