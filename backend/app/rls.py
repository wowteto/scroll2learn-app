"""Request-scoped PostgreSQL RLS context helpers.

SQLite is a local-only development stand-in and has no RLS. On PostgreSQL,
`get_current_user` / `require_admin` set transaction-local GUCs that the RLS
policies in alembic/versions/0002_rls.py read via current_setting().
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings

settings = get_settings()


def set_user_context(db: Session, user_id: str) -> None:
    if settings.is_sqlite:
        return
    db.execute(text("SELECT set_config('app.user_id', :uid, true)"), {"uid": user_id})
    db.execute(text("SELECT set_config('app.role', 'user', true)"))


def set_admin_context(db: Session) -> None:
    if settings.is_sqlite:
        return
    db.execute(text("SELECT set_config('app.role', 'admin', true)"))
