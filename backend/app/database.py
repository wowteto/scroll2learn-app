from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

settings = get_settings()

connect_args = {"check_same_thread": False} if settings.is_sqlite else {}
engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    pool_pre_ping=True,
    future=True,
)

if settings.is_sqlite:

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_connection, _connection_record):  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_sqlite_columns() -> None:
    """create_all() cannot add columns to an existing SQLite table.

    Keep the local dev database usable across schema additions without forcing
    users to delete their browsing data.
    """
    if not settings.is_sqlite:
        return
    with engine.begin() as conn:
        rows = conn.exec_driver_sql("PRAGMA table_info(user_preferences)").fetchall()
        columns = {row[1] for row in rows}
        if columns and "active_topic" not in columns:
            conn.exec_driver_sql("ALTER TABLE user_preferences ADD COLUMN active_topic VARCHAR(64)")

        post_rows = conn.exec_driver_sql("PRAGMA table_info(posts)").fetchall()
        post_columns = {row[1] for row in post_rows}
        if post_columns and "visibility" not in post_columns:
            conn.exec_driver_sql("ALTER TABLE posts ADD COLUMN visibility VARCHAR(16) NOT NULL DEFAULT 'public'")
        if post_columns and "user_id" not in post_columns:
            conn.exec_driver_sql("ALTER TABLE posts ADD COLUMN user_id VARCHAR(36)")
        if post_columns and "material_id" not in post_columns:
            conn.exec_driver_sql("ALTER TABLE posts ADD COLUMN material_id VARCHAR(36)")
        if post_columns and "report_count" not in post_columns:
            conn.exec_driver_sql("ALTER TABLE posts ADD COLUMN report_count INTEGER NOT NULL DEFAULT 0")

        source_rows = conn.exec_driver_sql("PRAGMA table_info(post_sources)").fetchall()
        source_columns = {row[1] for row in source_rows}
        if source_columns and "domain" not in source_columns:
            conn.exec_driver_sql("ALTER TABLE post_sources ADD COLUMN domain VARCHAR(200) NOT NULL DEFAULT ''")
        if source_columns and "verification_status" not in source_columns:
            conn.exec_driver_sql(
                "ALTER TABLE post_sources ADD COLUMN verification_status VARCHAR(16) NOT NULL DEFAULT 'unverified'"
            )
        if source_columns and "http_status" not in source_columns:
            conn.exec_driver_sql("ALTER TABLE post_sources ADD COLUMN http_status INTEGER")
        if source_columns and "verified_at" not in source_columns:
            conn.exec_driver_sql("ALTER TABLE post_sources ADD COLUMN verified_at DATETIME")
        if source_columns and "verification_error" not in source_columns:
            conn.exec_driver_sql("ALTER TABLE post_sources ADD COLUMN verification_error TEXT NOT NULL DEFAULT ''")

        user_rows = conn.exec_driver_sql("PRAGMA table_info(users)").fetchall()
        user_columns = {row[1] for row in user_rows}
        if user_columns and "email" not in user_columns:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN email VARCHAR(255)")
        if user_columns and "password_hash" not in user_columns:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN password_hash TEXT")
        if user_columns and "account_type" not in user_columns:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN account_type VARCHAR(16) NOT NULL DEFAULT 'anonymous'")
        if user_columns and "legal_acceptances" not in user_columns:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN legal_acceptances TEXT NOT NULL DEFAULT '{}'")
        if user_columns and "email_verified" not in user_columns:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN email_verified BOOLEAN NOT NULL DEFAULT 1")
        if user_columns and "email_code_hash" not in user_columns:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN email_code_hash VARCHAR(64)")
        if user_columns and "email_code_expires" not in user_columns:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN email_code_expires DATETIME")
        if user_columns and "email_code_purpose" not in user_columns:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN email_code_purpose VARCHAR(16) NOT NULL DEFAULT ''")
        conn.exec_driver_sql("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users(email)")
        attempt_columns = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(quiz_attempts)").fetchall()}
        if attempt_columns and "level" not in attempt_columns:
            conn.exec_driver_sql("ALTER TABLE quiz_attempts ADD COLUMN level INTEGER NOT NULL DEFAULT 1")
