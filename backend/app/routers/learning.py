from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import (
    AIPersona,
    KnowledgeEdge,
    KnowledgeNode,
    LearningEvent,
    Notification,
    Post,
    PostReaction,
    User,
    UserMastery,
    UserPreference,
    UserProfile,
)
from app.serializers import mastery_item, post_card
from app.services import ai, learning, recommender, progress
from app.timeutils import iso_utc

router = APIRouter(prefix="/learning", tags=["learning"])

EVENT_TYPES = {
    "view",
    "like",
    "collect",
    "comment",
    "question",
    "quiz",
    "explain",
    "review",
    "skip",
    "goal",
    "material_lesson",
}
LEVEL_UP = {"beginner": 1, "intermediate": 2, "advanced": 3}


class EventIn(BaseModel):
    type: str
    post_id: str | None = None
    node_id: str | None = None
    payload: dict = Field(default_factory=dict)


class GoalIn(BaseModel):
    goal: str = Field(min_length=1, max_length=200)


class QuizIn(BaseModel):
    node_id: str
    answers: list[int]
    post_id: str | None = None
    level: int = Field(default=1, ge=1, le=3)


class ReviewIn(BaseModel):
    node_id: str


class ExplainIn(BaseModel):
    node_id: str
    text: str = Field(min_length=8, max_length=2000)


def _bundle(db: Session, user: User) -> tuple[UserProfile, UserPreference | None]:
    profile = db.get(UserProfile, user.id)
    if profile is None:
        raise HTTPException(status_code=500, detail="用户资料缺失")
    return profile, db.get(UserPreference, user.id)


def _cards(db: Session, posts: list[Post], user_id: str) -> list[dict]:
    if not posts:
        return []
    personas = {
        persona.id: persona
        for persona in db.scalars(select(AIPersona).where(AIPersona.id.in_({p.author_persona_id for p in posts}))).all()
    }
    nodes_by_post = recommender._post_nodes(db, [post.id for post in posts])
    rows = db.execute(
        select(PostReaction.post_id, PostReaction.kind).where(
            PostReaction.user_id == user_id,
            PostReaction.post_id.in_([post.id for post in posts]),
            PostReaction.status == "active",
        )
    ).all()
    reactions = {(post_id, kind) for post_id, kind in rows}
    items = []
    for post in posts:
        author = personas.get(post.author_persona_id)
        if author is None:
            continue
        items.append(
            post_card(
                post,
                author,
                nodes_by_post.get(post.id, []),
                liked=(post.id, "like") in reactions,
                collected=(post.id, "collect") in reactions,
            )
        )
    return items


@router.post("/events")
def record_learning_event(
    payload: EventIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if payload.type not in EVENT_TYPES:
        raise HTTPException(status_code=400, detail="未知的学习事件")
    profile, _ = _bundle(db, user)
    post = db.get(Post, payload.post_id) if payload.post_id else None
    node = db.get(KnowledgeNode, payload.node_id) if payload.node_id else None
    if payload.post_id and post is None:
        raise HTTPException(status_code=404, detail="帖子不存在")
    if payload.node_id and node is None:
        raise HTTPException(status_code=404, detail="知识点不存在")
    if post is not None and node is None:
        nodes = learning.nodes_for_post(db, post.id)
        node = nodes[0] if nodes else None
    event = learning.record_event(db, user, profile, payload.type, post=post, node=node, payload=payload.payload)
    db.commit()
    return {"ok": True, "event_id": event.id, "evidence": "interest" if payload.type in {"view", "like"} else "participation"}


@router.get("/roadmap")
def roadmap(
    topic: str = "",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    from app import curricula
    from app.models import UserMastery

    key = curricula.match_key(topic)
    topic = key or topic
    stages = curricula.match(topic)
    if not stages:
        return {"topic": topic, "stages": [], "note": "没有内置路线；可以直接生成自定义主题。"}
    mastery = {row.node_id: row.score for row in db.scalars(select(UserMastery).where(UserMastery.user_id == user.id)).all()}
    nodes = list(db.scalars(select(KnowledgeNode).where(KnowledgeNode.domain == topic[:64])).all())
    blocked = False
    payload = []
    for stage in stages:
        prefix = stage["name"] + "·"
        owned = [node for node in nodes if node.name.startswith(prefix)]
        if blocked:
            status = "locked"
        elif not owned:
            status = "ready"
        elif all(int(mastery.get(node.id, 0)) >= 70 for node in owned):
            status = "mastered"
        else:
            status = "current"
            blocked = True
        payload.append({**stage, "status": status, "done": sum(1 for node in owned if int(mastery.get(node.id, 0)) >= 70), "total": len(owned)})
    return {
        "topic": topic,
        "stages": payload,
        "note": "前一个阶段全部掌握（≥70）后才会解锁下一阶；内容按需生成。",
    }


@router.get("/next-step")
def next_step(
    domain: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    from app.models import UserPreference

    prefs = db.get(UserPreference, user.id)
    if not domain and prefs and prefs.active_topic:
        domain = prefs.active_topic[:64]
    result = progress.next_step(db, user, domain=domain)
    db.commit()
    return result


def _node_post_id(db: Session, node_id: str) -> str | None:
    from app.models import Post, PostKnowledge

    return db.scalar(
        select(Post.id)
        .join(PostKnowledge, PostKnowledge.post_id == Post.id)
        .where(PostKnowledge.node_id == node_id, Post.status == "published", Post.visibility == "public")
        .order_by(Post.quality_score.desc())
        .limit(1)
    )

class SkipIn(BaseModel):
    node_id: str
    days: int = 14


@router.post("/skip")
def skip_node(
    payload: SkipIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    from datetime import timedelta

    from app.models import LearningEvent, new_id

    db.add(
        LearningEvent(
            id=new_id(),
            user_id=user.id,
            node_id=payload.node_id,
            type="skip_node",
            payload={"days": max(1, min(90, payload.days))},
        )
    )
    db.commit()
    return {"ok": True, "node_id": payload.node_id, "days": payload.days}


@router.get("/dashboard")
def dashboard(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    profile, prefs = _bundle(db, user)
    all_nodes = list(db.scalars(select(KnowledgeNode).order_by(KnowledgeNode.domain, KnowledgeNode.difficulty)).all())
    mastery_rows = {
        row.node_id: row
        for row in db.scalars(select(UserMastery).where(UserMastery.user_id == user.id)).all()
    }
    due = learning.due_reviews(db, user.id)

    graph_nodes = []
    for node in all_nodes:
        mastery = mastery_rows.get(node.id)
        graph_nodes.append(
            {
                "id": node.id,
                "slug": node.slug,
                "name": node.name,
                "domain": node.domain,
                "difficulty": node.difficulty,
                "score": mastery.score if mastery else 0,
                "evidence_level": mastery.evidence_level if mastery else "interest",
            }
        )
    edges = [
        {"from": edge.from_node_id, "to": edge.to_node_id, "relation": edge.relation}
        for edge in db.scalars(select(KnowledgeEdge)).all()
    ]

    active = sum(1 for row in mastery_rows.values() if row.score > 0)
    mastered = sum(1 for row in mastery_rows.values() if row.score >= 80)
    events_total = db.scalar(select(func.count(LearningEvent.id)).where(LearningEvent.user_id == user.id))
    recent_events = list(
        db.scalars(
            select(LearningEvent)
            .where(LearningEvent.user_id == user.id)
            .order_by(LearningEvent.created_at.desc())
            .limit(8)
        ).all()
    )

    collect_ids = list(
        db.scalars(
            select(PostReaction.post_id).where(
                PostReaction.user_id == user.id,
                PostReaction.kind == "collect",
                PostReaction.status == "active",
            )
        ).all()
    )
    collected_posts = list(db.scalars(select(Post).where(Post.id.in_(collect_ids))).all()) if collect_ids else []

    plan_nodes = []
    if profile.goal:
        plan = learning.offline_goal_plan(profile.goal, all_nodes, sorted({node.domain for node in all_nodes}))
        by_slug = {node.slug: node for node in all_nodes}
        plan_nodes = [by_slug[slug] for slug in plan.get("node_slugs", []) if slug in by_slug]

    return {
        "profile": {
            "display_name": profile.display_name,
            "avatar_seed": profile.avatar_seed,
            "goal": profile.goal,
            "level": profile.level,
            "streak_days": profile.streak_days,
            "text_scale": profile.text_scale,
            "pace_mode": profile.pace_mode,
        },
        "preferences": {
            "topics": (prefs.topics or []) if prefs else [],
            "theme": prefs.theme if prefs else "system",
            "persona_settings": (prefs.persona_settings or {}) if prefs else {},
        },
        "stats": {
            "active_nodes": active,
            "mastered_nodes": mastered,
            "due_reviews": len(due),
            "events": int(events_total or 0),
            "streak_days": profile.streak_days,
        },
        "mastery": [
            mastery_item(node, mastery_rows.get(node.id))
            for node in all_nodes
            if node.id in mastery_rows
        ],
        "due_reviews": [
            {
                **mastery_item(node, mastery),
                "next_review_at": iso_utc(mastery.next_review_at),
            }
            for node, mastery in due
        ],
        "graph": {"nodes": graph_nodes, "edges": edges},
        "plan_nodes": [mastery_item(node, mastery_rows.get(node.id)) for node in plan_nodes],
        "recent_events": [
            {
                "id": event.id,
                "type": event.type,
                "post_id": event.post_id,
                "node_id": event.node_id,
                "payload": event.payload,
                "created_at": iso_utc(event.created_at),
            }
            for event in recent_events
        ],
        "collections": _cards(db, collected_posts, user.id),
    }


@router.post("/goal")
async def set_goal(
    payload: GoalIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    profile, prefs = _bundle(db, user)
    all_nodes = list(db.scalars(select(KnowledgeNode)).all())
    domains = sorted({node.domain for node in all_nodes})
    plan, result = await learning.generate_goal_plan(db, user, payload.goal.strip(), all_nodes, domains)

    profile.goal = payload.goal.strip()
    if prefs is not None:
        # 锁定原始目标文本（与 expand 生成的内容同一命名空间）
        prefs.active_topic = payload.goal.strip()[:64]
        prefs.topics = list(dict.fromkeys([*(prefs.topics or []), payload.goal.strip()[:64]]))
    learning.record_event(db, user, profile, "goal", payload={"goal": payload.goal.strip(), "domain": plan.get("domain", "")})
    db.commit()

    by_slug = {node.slug: node for node in all_nodes}
    plan_nodes = [by_slug[slug] for slug in plan.get("node_slugs", []) if slug in by_slug]
    if plan.get("domain"):
        posts = list(
            db.scalars(
                select(Post)
                .where(Post.domain == plan["domain"], Post.status == "published")
                .order_by(Post.quality_score.desc(), Post.published_at.desc())
                .limit(4)
            ).all()
        )
    else:
        posts = []
    provider = ai.resolve_provider()
    return {
        "goal": profile.goal,
        "covered": bool(plan.get("covered")),
        "domain": plan.get("domain", ""),
        "reason": plan.get("reason", ""),
        "suggestions": plan.get("suggestions", []),
        "nodes": [mastery_item(node, None) for node in plan_nodes],
        "posts": _cards(db, posts, user.id),
        "ai": {"provider": result.provider, "offline": provider.offline, "model": result.model},
        "message": "已保存学习目标，按前置顺序慢慢来。" if plan.get("covered") else "当前 MVP 还没覆盖这个领域，先选一个相近主题。",
    }


@router.post("/quiz")
def submit_quiz(
    payload: QuizIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    profile, _ = _bundle(db, user)
    node = db.get(KnowledgeNode, payload.node_id)
    if node is None:
        raise HTTPException(status_code=404, detail="知识点不存在")
    if not node.quiz:
        raise HTTPException(status_code=400, detail="这个知识点还没有测验")
    if not payload.answers:
        raise HTTPException(status_code=400, detail="请选择一个答案")
    result = learning.grade_quiz(db, user, profile, node, payload.answers, payload.post_id, level=payload.level)
    db.commit()
    return result


@router.post("/review")
def review(
    payload: ReviewIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    profile, _ = _bundle(db, user)
    node = db.get(KnowledgeNode, payload.node_id)
    if node is None:
        raise HTTPException(status_code=404, detail="知识点不存在")
    result = learning.review_node(db, user, profile, node)
    db.commit()
    return result


@router.post("/explain")
async def explain(
    payload: ExplainIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    profile, _ = _bundle(db, user)
    node = db.get(KnowledgeNode, payload.node_id)
    if node is None:
        raise HTTPException(status_code=404, detail="知识点不存在")
    evaluation, result = await learning.evaluate_explanation(db, user, node, payload.text.strip())
    mastery = learning.apply_explanation(db, user, profile, node, evaluation)
    db.commit()
    return {
        "evaluation": evaluation,
        "mastery": mastery,
        "ai": {"provider": result.provider, "model": result.model, "offline": result.provider == "offline-engine"},
        "note": "掌握度只由测验、解释和复习推进；刷帖与点赞不会直接加掌握度。",
    }


@router.get("/node/{slug}")
def node_detail(
    slug: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    from app.models import KnowledgeEdge, UserMastery
    from app.serializers import _quiz_view

    node = db.scalar(select(KnowledgeNode).where(KnowledgeNode.slug == slug))
    if node is None:
        raise HTTPException(status_code=404, detail="知识点不存在")
    row = db.scalar(
        select(UserMastery).where(UserMastery.user_id == user.id, UserMastery.node_id == node.id)
    )
    prereq = db.scalar(
        select(KnowledgeEdge).where(KnowledgeEdge.to_node_id == node.id, KnowledgeEdge.relation == "prerequisite")
    )
    parent = db.get(KnowledgeNode, prereq.from_node_id) if prereq else None
    return {
        "node": {
            "id": node.id,
            "slug": node.slug,
            "name": node.name,
            "domain": node.domain,
            "summary": node.summary,
            "difficulty": node.difficulty,
            "quiz": _quiz_view(node.quiz),
        },
        "mastery": {
            "score": row.score if row else 0,
            "evidence_level": row.evidence_level if row else "none",
            "next_review_at": iso_utc(row.next_review_at) if row else None,
        },
        "prerequisite": {"slug": parent.slug, "name": parent.name} if parent else None,
        "post_id": _node_post_id(db, node.id),
    }


@router.get("/graph")
def graph(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    rows = recommender.mastery_map(db, user.id)
    nodes = list(db.scalars(select(KnowledgeNode)).all())
    edges = list(db.scalars(select(KnowledgeEdge)).all())
    return {
        "nodes": [
            {
                "id": node.id,
                "slug": node.slug,
                "name": node.name,
                "domain": node.domain,
                "score": rows[node.id].score if node.id in rows else 0,
                "post_id": _node_post_id(db, node.id),
            }
            for node in nodes
        ],
        "edges": [{"from": edge.from_node_id, "to": edge.to_node_id, "relation": edge.relation} for edge in edges],
    }
