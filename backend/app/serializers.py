"""Response serializers shared by API routes."""

from __future__ import annotations

from datetime import datetime

from app.models import AIPersona, Comment, KnowledgeNode, Post, PostSource, User, UserProfile
from app.timeutils import iso_utc


def iso(value: datetime | None) -> str | None:
    return iso_utc(value)


def persona_dict(persona: AIPersona) -> dict:
    return {
        "id": persona.id,
        "key": persona.key,
        "name": persona.name,
        "emoji": persona.emoji,
        "style": persona.style,
        "is_ai": True,
        "label": "AI 人格",
    }


def user_public(user: User, profile: UserProfile | None) -> dict:
    return {
        "id": user.id,
        "handle": user.handle,
        "display_name": profile.display_name if profile else "学习者",
        "avatar_seed": profile.avatar_seed if profile else "spark",
        "is_anonymous": user.is_anonymous,
        "is_ai": False,
    }


def post_card(
    post: Post,
    author: AIPersona,
    nodes: list[KnowledgeNode],
    *,
    reason: str = "",
    liked: bool = False,
    collected: bool = False,
) -> dict:
    return {
        "id": post.id,
        "type": post.type,
        "title": post.title,
        "summary": post.summary,
        "key_point": (post.core_points or [post.summary])[0],
        "cover": post.cover or {},
        "topic": post.topic,
        "domain": post.domain,
        "difficulty": post.difficulty,
        "learn_goal": post.learn_goal,
        "author": persona_dict(author),
        "tags": [node.name for node in nodes[:3]],
        "counts": {
            "likes_ai": post.like_count_ai,
            "likes_real": post.like_count_real,
            "comments_ai": post.comment_count_ai,
            "comments_real": post.comment_count_real,
        },
        "liked": liked,
        "collected": collected,
        "reason": reason,
        "ai": {
            "generated": post.ai_generated,
            "provider": post.provider,
            "model": post.model,
            "label": "AI 博主" if post.ai_generated else "教材整理",
        },
        "published_at": iso(post.published_at),
    }


def _quiz_view(quiz):
    """Keep the old flat shape for clients while exposing tiers."""
    if isinstance(quiz, dict) and isinstance(quiz.get("tiers"), list) and quiz["tiers"]:
        first = dict(quiz["tiers"][0])
        first["tiers"] = quiz["tiers"]
        return first
    return quiz


def post_detail(
    post: Post,
    author: AIPersona,
    nodes: list[KnowledgeNode],
    sources: list[PostSource],
    *,
    liked: bool = False,
    collected: bool = False,
    mastery: dict[str, dict] | None = None,
) -> dict:
    data = post_card(post, author, nodes, reason="", liked=liked, collected=collected)
    data["author"] = {**data["author"], "is_host": True, "long_term": True}
    data.update(
        {
            "body": post.body,
            "core_points": post.core_points or [],
            "prerequisites": post.prerequisites or [],
            "discussion_question": post.discussion_question,
            "sources": [
                {
                    "id": source.id,
                    "title": source.title,
                    "url": source.url,
                    "publisher": source.publisher,
                    "credibility": source.credibility,
                    "note": source.note,
                    "domain": source.domain,
                    "verification_status": source.verification_status,
                    "http_status": source.http_status,
                    "verified_at": iso(source.verified_at),
                    "verification_error": source.verification_error,
                }
                for source in sources
            ],
            "knowledge_nodes": [
                {
                    "id": node.id,
                    "slug": node.slug,
                    "name": node.name,
                    "domain": node.domain,
                    "summary": node.summary,
                    "difficulty": node.difficulty,
                    "quiz": _quiz_view(node.quiz),
                    "mastery": (mastery or {}).get(node.id),
                }
                for node in nodes
            ],
        }
    )
    return data


def comment_item(comment: Comment, author: dict, persona: AIPersona | None) -> dict:
    return {
        "id": comment.id,
        "post_id": comment.post_id,
        "parent_id": comment.parent_id,
        "root_id": comment.root_id,
        "depth": comment.depth,
        "body": comment.body,
        "is_ai": comment.is_ai,
        "persona": persona_dict(persona) if persona else None,
        "author": author,
        "provider": comment.provider,
        "model": comment.model,
        "created_at": iso(comment.created_at),
        "replies": [],
    }


def mastery_item(node: KnowledgeNode, mastery) -> dict:
    return {
        "node_id": node.id,
        "slug": node.slug,
        "name": node.name,
        "domain": node.domain,
        "summary": node.summary,
        "difficulty": node.difficulty,
        "score": mastery.score if mastery else 0,
        "evidence_level": mastery.evidence_level if mastery else "interest",
        "attempts": mastery.attempts if mastery else 0,
        "correct": mastery.correct if mastery else 0,
        "streak": mastery.streak if mastery else 0,
        "last_studied_at": iso(mastery.last_studied_at) if mastery else None,
        "next_review_at": iso(mastery.next_review_at) if mastery else None,
    }
