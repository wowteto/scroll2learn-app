"""email verification and password reset codes

Revision ID: 0008_email_codes
Revises: 0007_accounts
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0008_email_codes"
down_revision: Union[str, None] = "0007_accounts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column("email_code_hash", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("email_code_expires", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("email_code_purpose", sa.String(length=16), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("email_code_purpose")
        batch_op.drop_column("email_code_expires")
        batch_op.drop_column("email_code_hash")
        batch_op.drop_column("email_verified")
