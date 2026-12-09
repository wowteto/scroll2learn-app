"""email accounts and legal acceptances

Revision ID: 0007_accounts
Revises: 0006_source_grounding
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007_accounts"
down_revision: Union[str, None] = "0006_source_grounding"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("email", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("password_hash", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column("account_type", sa.String(length=16), nullable=False, server_default="anonymous")
        )
        batch_op.add_column(sa.Column("legal_acceptances", sa.JSON(), nullable=False, server_default="{}"))
        batch_op.create_index("ix_users_email", ["email"], unique=True)


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_index("ix_users_email")
        batch_op.drop_column("legal_acceptances")
        batch_op.drop_column("account_type")
        batch_op.drop_column("password_hash")
        batch_op.drop_column("email")
