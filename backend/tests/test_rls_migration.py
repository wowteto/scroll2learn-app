"""Static checks for the production-only PostgreSQL security path.

Real RLS requires a PostgreSQL server; this machine has no Docker/Postgres.
These tests guarantee the migration still carries the policies and pgvector
setup, while tests/test_api.py covers application-level isolation on SQLite.
"""

from pathlib import Path

PRIVATE_TABLES = [
    "user_profiles",
    "user_preferences",
    "user_mastery",
    "learning_events",
    "feed_impressions",
    "notifications",
    "ai_generation_logs",
    "quiz_attempts",
    "feed_signals",
    "user_pulses",
]


def test_rls_migration_defines_policies_for_private_tables():
    text = Path("alembic/versions/0002_rls.py").read_text(encoding="utf-8")
    assert "ENABLE ROW LEVEL SECURITY" in text
    assert "FORCE ROW LEVEL SECURITY" in text
    assert "current_setting('app.user_id'" in text
    for table in PRIVATE_TABLES[:8]:
        assert table in text
    assert "postgresql" in text


def test_feed_pulse_migration_creates_private_tables_with_rls():
    text = Path("alembic/versions/0003_feed_pulse.py").read_text(encoding="utf-8")
    assert "feed_signals" in text
    assert "user_pulses" in text
    assert "ENABLE ROW LEVEL SECURITY" in text
    assert "FORCE ROW LEVEL SECURITY" in text
    assert "current_setting('app.user_id'" in text


def test_persona_materials_migration_creates_private_tables_and_topic():
    text = Path("alembic/versions/0004_persona_materials.py").read_text(encoding="utf-8")
    for table in ["persona_memories", "persona_relationships", "learning_materials", "material_lessons"]:
        assert table in text
    assert "active_topic" in text
    assert "ENABLE ROW LEVEL SECURITY" in text
    assert "FORCE ROW LEVEL SECURITY" in text


def test_book_posts_migration_adds_visibility_and_rls():
    text = Path("alembic/versions/0005_book_posts.py").read_text(encoding="utf-8")
    assert "visibility" in text
    assert "user_id" in text
    assert "material_id" in text
    assert "ENABLE ROW LEVEL SECURITY" in text
    assert "posts_visibility_policy" in text


def test_source_grounding_migration_adds_status_and_reports_rls():
    text = Path("alembic/versions/0006_source_grounding.py").read_text(encoding="utf-8")
    assert "verification_status" in text
    assert "content_reports" in text
    assert "report_count" in text
    assert "ENABLE ROW LEVEL SECURITY" in text
    assert "current_setting('app.user_id'" in text


def test_accounts_migration_adds_email_password_and_legal():
    text = Path("alembic/versions/0007_accounts.py").read_text(encoding="utf-8")
    assert "email" in text
    assert "password_hash" in text
    assert "account_type" in text
    assert "legal_acceptances" in text


def test_email_codes_migration_adds_verification_fields():
    text = Path("alembic/versions/0008_email_codes.py").read_text(encoding="utf-8")
    assert "email_verified" in text
    assert "email_code_hash" in text
    assert "email_code_expires" in text
    assert "email_code_purpose" in text


def test_initial_migration_enables_pgvector():
    text = Path("alembic/versions/0242a181b604_initial_schema.py").read_text(encoding="utf-8")
    assert "CREATE EXTENSION IF NOT EXISTS vector" in text
    assert "vector(1536)" in text
    assert "hnsw" in text
