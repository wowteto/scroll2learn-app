"""SQLAlchemy models for 刷学.

Design notes:
- UUID primary keys are stored as strings so the same models run on SQLite
  locally and PostgreSQL in production.
- Every private row carries user_id. Route-level queries always filter by the
  authenticated user; PostgreSQL adds RLS as defense in depth (see alembic).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def new_id() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class User(Base, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        Index("ix_users_email", "email"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    handle: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_code_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    email_code_expires: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    email_code_purpose: Mapped[str] = mapped_column(String(16), default="", nullable=False)
    account_type: Mapped[str] = mapped_column(String(16), default="anonymous", nullable=False)
    legal_acceptances: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    role: Mapped[str] = mapped_column(String(16), default="user", nullable=False)
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)


class UserProfile(Base, TimestampMixin):
    __tablename__ = "user_profiles"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(64), nullable=False)
    avatar_seed: Mapped[str] = mapped_column(String(32), default="spark", nullable=False)
    goal: Mapped[str | None] = mapped_column(String(200), nullable=True)
    level: Mapped[str] = mapped_column(String(16), default="beginner", nullable=False)
    ai_tone: Mapped[str] = mapped_column(String(16), default="mix", nullable=False)
    text_scale: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    pace_mode: Mapped[str] = mapped_column(String(16), default="normal", nullable=False)
    onboarded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    streak_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_active_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)


class UserPreference(Base, TimestampMixin):
    __tablename__ = "user_preferences"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    topics: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    persona_settings: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    notification_settings: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    theme: Mapped[str] = mapped_column(String(16), default="system", nullable=False)
    active_topic: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)


class AIPersona(Base, TimestampMixin):
    __tablename__ = "ai_personas"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    key: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(48), nullable=False)
    emoji: Mapped[str] = mapped_column(String(16), nullable=False)
    style: Mapped[str] = mapped_column(String(32), nullable=False)
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Post(Base, TimestampMixin):
    __tablename__ = "posts"
    __table_args__ = (
        Index("ix_posts_topic_status", "topic", "status"),
        Index("ix_posts_published_at", "published_at"),
        Index("ix_posts_visibility_user", "visibility", "user_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    author_persona_id: Mapped[str] = mapped_column(String(36), ForeignKey("ai_personas.id"), nullable=False)
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    visibility: Mapped[str] = mapped_column(String(16), default="public", nullable=False)
    material_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("learning_materials.id", ondelete="CASCADE"), nullable=True)
    type: Mapped[str] = mapped_column(String(16), default="EXPLAIN", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    cover: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    topic: Mapped[str] = mapped_column(String(64), nullable=False)
    domain: Mapped[str] = mapped_column(String(64), nullable=False)
    difficulty: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    learn_goal: Mapped[str] = mapped_column(Text, nullable=False)
    core_points: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    prerequisites: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    discussion_question: Mapped[str] = mapped_column(Text, nullable=False)
    ai_generated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(32), default="seed", nullable=False)
    model: Mapped[str] = mapped_column(String(64), default="curated", nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, default=0.9, nullable=False)
    report_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    like_count_ai: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    like_count_real: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comment_count_ai: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comment_count_real: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="published", nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PostSource(Base, TimestampMixin):
    __tablename__ = "post_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    post_id: Mapped[str] = mapped_column(String(36), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    publisher: Mapped[str] = mapped_column(String(120), nullable=False)
    credibility: Mapped[str] = mapped_column(String(32), default="reference", nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    domain: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    verification_status: Mapped[str] = mapped_column(String(16), default="unverified", nullable=False)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_error: Mapped[str] = mapped_column(Text, default="", nullable=False)


class ContentReport(Base, TimestampMixin):
    __tablename__ = "content_reports"
    __table_args__ = (
        Index("ix_content_reports_post", "post_id"),
        Index("ix_content_reports_user_time", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    post_id: Mapped[str] = mapped_column(String(36), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False)
    reason: Mapped[str] = mapped_column(String(24), default="other", nullable=False)
    detail: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="open", nullable=False)


class Comment(Base, TimestampMixin):
    __tablename__ = "comments"
    __table_args__ = (
        Index("ix_comments_post_root", "post_id", "root_id"),
        Index("ix_comments_user", "user_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    post_id: Mapped[str] = mapped_column(String(36), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    parent_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("comments.id", ondelete="CASCADE"), nullable=True)
    root_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("comments.id", ondelete="CASCADE"), nullable=True)
    depth: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_ai: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    persona_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("ai_personas.id"), nullable=True)
    provider: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    model: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    like_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)


class PostReaction(Base, TimestampMixin):
    __tablename__ = "post_reactions"
    __table_args__ = (
        UniqueConstraint("user_id", "post_id", "kind", name="uq_reaction_user_post_kind"),
        Index("ix_reactions_post", "post_id", "kind"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    post_id: Mapped[str] = mapped_column(String(36), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)


class KnowledgeNode(Base, TimestampMixin):
    __tablename__ = "knowledge_nodes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    domain: Mapped[str] = mapped_column(String(64), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    difficulty: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    quiz: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="published", nullable=False)


class KnowledgeEdge(Base, TimestampMixin):
    __tablename__ = "knowledge_edges"
    __table_args__ = (
        UniqueConstraint("from_node_id", "to_node_id", "relation", name="uq_edge"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    from_node_id: Mapped[str] = mapped_column(String(36), ForeignKey("knowledge_nodes.id", ondelete="CASCADE"), nullable=False)
    to_node_id: Mapped[str] = mapped_column(String(36), ForeignKey("knowledge_nodes.id", ondelete="CASCADE"), nullable=False)
    relation: Mapped[str] = mapped_column(String(24), default="prerequisite", nullable=False)


class PostKnowledge(Base, TimestampMixin):
    __tablename__ = "post_knowledge"
    __table_args__ = (
        UniqueConstraint("post_id", "node_id", name="uq_post_node"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    post_id: Mapped[str] = mapped_column(String(36), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False)
    node_id: Mapped[str] = mapped_column(String(36), ForeignKey("knowledge_nodes.id", ondelete="CASCADE"), nullable=False)
    weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)


class UserMastery(Base, TimestampMixin):
    __tablename__ = "user_mastery"
    __table_args__ = (
        UniqueConstraint("user_id", "node_id", name="uq_mastery_user_node"),
        Index("ix_mastery_user_review", "user_id", "next_review_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    node_id: Mapped[str] = mapped_column(String(36), ForeignKey("knowledge_nodes.id", ondelete="CASCADE"), nullable=False)
    score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    evidence_level: Mapped[str] = mapped_column(String(16), default="interest", nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_studied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)


class LearningEvent(Base, TimestampMixin):
    __tablename__ = "learning_events"
    __table_args__ = (
        Index("ix_events_user_time", "user_id", "created_at"),
        Index("ix_events_post", "post_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    post_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("posts.id", ondelete="SET NULL"), nullable=True)
    node_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("knowledge_nodes.id", ondelete="SET NULL"), nullable=True)
    type: Mapped[str] = mapped_column(String(24), nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class FeedImpression(Base, TimestampMixin):
    __tablename__ = "feed_impressions"
    __table_args__ = (
        Index("ix_impressions_user_time", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    post_id: Mapped[str] = mapped_column(String(36), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)


class FeedSignal(Base, TimestampMixin):
    """Raw per-card scroll behavior, always private to one user."""

    __tablename__ = "feed_signals"
    __table_args__ = (
        Index("ix_feed_signals_user_time", "user_id", "created_at"),
        Index("ix_feed_signals_post", "post_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    post_id: Mapped[str] = mapped_column(String(36), ForeignKey("posts.id", ondelete="CASCADE"), nullable=False)
    session_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    visible_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_ratio: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    scroll_speed: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    opened: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    action: Mapped[str] = mapped_column(String(16), default="skip", nullable=False)


class UserPulse(Base, TimestampMixin):
    """Explainable aggregate derived from recent scroll signals."""

    __tablename__ = "user_pulses"

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    focus_topic: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    pace: Mapped[str] = mapped_column(String(16), default="balanced", nullable=False)
    difficulty_target: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    signal_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skip_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    deep_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    exploration: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    interests: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    type_affinity: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    confidence: Mapped[str] = mapped_column(String(16), default="low", nullable=False)


class PersonaMemory(Base, TimestampMixin):
    """Long-term per-user memory for one AI persona."""

    __tablename__ = "persona_memories"
    __table_args__ = (
        UniqueConstraint("user_id", "persona_id", name="uq_persona_memory_user_persona"),
        Index("ix_persona_memories_user", "user_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    persona_id: Mapped[str] = mapped_column(String(36), ForeignKey("ai_personas.id", ondelete="CASCADE"), nullable=False)
    topics: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    recent_points: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    last_post_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("posts.id", ondelete="SET NULL"), nullable=True)
    interaction_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)


class PersonaRelationship(Base, TimestampMixin):
    """Per-user relationship between two AI personas (not a public follower count)."""

    __tablename__ = "persona_relationships"
    __table_args__ = (
        UniqueConstraint("user_id", "persona_a_id", "persona_b_id", name="uq_persona_relationship"),
        Index("ix_persona_relationships_user", "user_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    persona_a_id: Mapped[str] = mapped_column(String(36), ForeignKey("ai_personas.id", ondelete="CASCADE"), nullable=False)
    persona_b_id: Mapped[str] = mapped_column(String(36), ForeignKey("ai_personas.id", ondelete="CASCADE"), nullable=False)
    interactions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    affinity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_topic: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)


class LearningMaterial(Base, TimestampMixin):
    """User-owned imported textbook. Private, never published."""

    __tablename__ = "learning_materials"
    __table_args__ = (
        Index("ix_materials_user_time", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    source_type: Mapped[str] = mapped_column(String(16), default="paste", nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    lesson_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="ready", nullable=False)


class MaterialLesson(Base, TimestampMixin):
    __tablename__ = "material_lessons"
    __table_args__ = (
        UniqueConstraint("material_id", "position", name="uq_material_lesson_position"),
        Index("ix_material_lessons_user", "user_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    material_id: Mapped[str] = mapped_column(String(36), ForeignKey("learning_materials.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AIGenerationLog(Base, TimestampMixin):
    __tablename__ = "ai_generation_logs"
    __table_args__ = (
        Index("ix_ai_logs_user_time", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    task: Mapped[str] = mapped_column(String(32), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_template_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    prompt_key: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    success: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error: Mapped[str] = mapped_column(Text, default="", nullable=False)


class PromptTemplate(Base, TimestampMixin):
    __tablename__ = "prompt_templates"
    __table_args__ = (
        UniqueConstraint("key", "version", name="uq_prompt_key_version"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    key: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    variables: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    model_task: Mapped[str] = mapped_column(String(32), default="post", nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_time", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    type: Mapped[str] = mapped_column(String(24), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    link: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class QuizAttempt(Base, TimestampMixin):
    __tablename__ = "quiz_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    node_id: Mapped[str] = mapped_column(String(36), ForeignKey("knowledge_nodes.id", ondelete="CASCADE"), nullable=False)
    post_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("posts.id", ondelete="SET NULL"), nullable=True)
    answers: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class MemoryEvent(Base, TimestampMixin):
    """Structured long-term memory: one row per interaction worth remembering."""

    __tablename__ = "memory_events"
    __table_args__ = (
        Index("ix_memory_events_user_time", "user_id", "created_at"),
        Index("ix_memory_events_user_kind", "user_id", "kind"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    persona_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("ai_personas.id", ondelete="SET NULL"), nullable=True
    )
    post_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("posts.id", ondelete="SET NULL"), nullable=True)
    kind: Mapped[str] = mapped_column(String(16), default="chat", nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    detail: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    embedding: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(32), default="hash128", nullable=False)
    source: Mapped[str] = mapped_column(String(16), default="ai_reply", nullable=False)


class UserModel(Base, TimestampMixin):
    """Consolidated picture of one learner, rebuilt from memory events."""

    __tablename__ = "user_models"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    traits: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    event_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
