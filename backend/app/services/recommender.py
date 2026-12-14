"""Rule-based, explainable feed ranking for the MVP."""

from __future__ import annotations

import base64
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    AIPersona,
    FeedImpression,
    KnowledgeEdge,
    KnowledgeNode,
    Post,
    PostKnowledge,
    PostReaction,
    User,
    UserMastery,
    UserPreference,
    UserProfile,
)
from app.services.learning import DOMAIN_KEYWORDS, now_utc


def encode_cursor(offset: int, exclude: set[str] | None = None) -> str:
    payload: dict = {"o": offset}
    if exclude:
        payload["x"] = sorted(exclude)
    raw = json.dumps(payload).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_cursor(cursor: str | None) -> tuple[int, set[str]]:
    if not cursor:
        return 0, set()
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        data = json.loads(raw)
        offset = max(0, int(data.get("o", 0)))
        exclude = {str(item) for item in data.get("x", []) if isinstance(item, str)}
        return offset, exclude
    except (ValueError, json.JSONDecodeError, UnicodeDecodeError, TypeError):
        return 0, set()


def recent_impressions(db: Session, user_id: str, limit: int = 24) -> set[str]:
    rows = db.scalars(
        select(FeedImpression.post_id)
        .where(FeedImpression.user_id == user_id)
        .order_by(FeedImpression.created_at.desc())
        .limit(limit)
    ).all()
    return set(rows)


def mastery_map(db: Session, user_id: str) -> dict[str, UserMastery]:
    return {
        row.node_id: row
        for row in db.scalars(select(UserMastery).where(UserMastery.user_id == user_id)).all()
    }


def due_node_ids(db: Session, user_id: str) -> set[str]:
    return set(
        db.scalars(
            select(UserMastery.node_id).where(
                UserMastery.user_id == user_id,
                UserMastery.next_review_at.is_not(None),
                UserMastery.next_review_at <= now_utc(),
                UserMastery.score > 0,
            )
        ).all()
    )


def _goal_matches(goal: str | None, post: Post) -> bool:
    if not goal:
        return False
    lowered = goal.lower()
    if post.domain.lower() in lowered or post.topic.lower() in lowered:
        return True
    return any(keyword in lowered for keyword in DOMAIN_KEYWORDS.get(post.domain, []))


def _post_nodes(db: Session, post_ids: list[str]) -> dict[str, list[KnowledgeNode]]:
    if not post_ids:
        return {}
    rows = db.execute(
        select(PostKnowledge.post_id, KnowledgeNode)
        .join(KnowledgeNode, KnowledgeNode.id == PostKnowledge.node_id)
        .where(PostKnowledge.post_id.in_(post_ids))
        .order_by(PostKnowledge.weight.desc())
    ).all()
    result: dict[str, list[KnowledgeNode]] = {}
    for post_id, node in rows:
        result.setdefault(post_id, []).append(node)
    return result


def _prerequisite_ids(db: Session, node_ids: set[str]) -> set[str]:
    if not node_ids:
        return set()
    return set(
        db.scalars(
            select(KnowledgeEdge.from_node_id).where(
                KnowledgeEdge.to_node_id.in_(node_ids),
                KnowledgeEdge.relation == "prerequisite",
            )
        ).all()
    )


def rank_post(
    post: Post,
    nodes: list[KnowledgeNode],
    *,
    profile: UserProfile,
    prefs: UserPreference | None,
    mastery: dict[str, UserMastery],
    due_ids: set[str],
    missing_prereq_ids: set[str],
    seen: set[str],
    pulse_data: dict | None = None,
) -> tuple[float, str]:
    default_reason = {
        "HOOK": "一个钩子问题，3 分钟先看懂",
        "EXPLAIN": "用一个例子讲清一个知识点",
        "DEBATE": "有真实观点差异，先看两种立场",
        "ADVANCED": "进阶内容，先补前置再回来",
        "REVIEW": "复习节奏到了，短篇巩固",
    }.get(post.type, "这篇用一个例子讲清一个知识点")
    score = post.quality_score * 0.30
    reason = default_reason

    if pulse_data and int(pulse_data.get("signal_count", 0)) > 0:
        pulse_interests = pulse_data.get("interests") or {}
        type_affinity = pulse_data.get("type_affinity") or {}
        score += 0.16 * float(pulse_interests.get(post.topic, 0.0))
        score += 0.05 * float(type_affinity.get(post.type, 0.0))
        target = int(pulse_data.get("difficulty_target", 1))
        score += 0.10 * (1.0 - abs(post.difficulty - target) / 4.0)
        gap = post.difficulty - target
        if gap > 0:
            score -= 0.045 * gap
        if gap >= 2:
            score -= 0.06
        if pulse_data.get("exploration"):
            focus = str(pulse_data.get("focus_topic", ""))
            score += -0.04 if post.topic == focus else 0.03

    pref_topics = set(prefs.topics or []) if prefs else set()
    if post.topic in pref_topics:
        score += 0.20

    goal_hit = _goal_matches(profile.goal, post)
    if goal_hit:
        score += 0.22

    due_hit = [node for node in nodes if node.id in due_ids]
    if due_hit:
        score += 0.20

    missing_hit = [node for node in nodes if node.id in missing_prereq_ids]
    if missing_hit:
        score += 0.15

    started = [node for node in nodes if node.id in mastery and mastery[node.id].score < 60]

    # Difficulty balance: prefer slightly challenging content.
    level = {"beginner": 1, "intermediate": 2, "advanced": 3}.get(profile.level, 1)
    score += 0.08 if abs(post.difficulty - level) <= 1 else 0.02

    # Freshness and exploration.
    published = post.published_at or now_utc()
    if published.tzinfo is None:
        published = published.replace(tzinfo=timezone.utc)
    days = max(0.0, (now_utc() - published).total_seconds() / 86400)
    score += 0.05 * (1.0 / (1.0 + days / 14.0))
    if post.id not in seen:
        score += 0.03

    # AI claims must never be the reason for ranking real learning value.
    score += 0.005 * min(post.like_count_ai, 100) / 100.0
    if post.report_count:
        score -= min(0.2, post.report_count * 0.06)

    pulse_reason = ""
    signal_count = int(pulse_data.get("signal_count", 0)) if pulse_data else 0
    if pulse_data and signal_count >= 3:
        focus = str(pulse_data.get("focus_topic", ""))
        target = int(pulse_data.get("difficulty_target", 1))
        base = int(pulse_data.get("difficulty_base", target))
        if focus and post.topic == focus:
            pulse_reason = f"你最近在「{focus}」停留更久，这篇接着往下讲"
        elif target < base and post.difficulty <= target:
            pulse_reason = "你最近快速划走了几篇高难度内容，这篇先把难度降一点"
        elif target > base and post.difficulty >= target:
            pulse_reason = "高难度内容你反而停得久，这篇加一点挑战"
        elif pulse_data.get("exploration") and focus and post.topic != focus:
            pulse_reason = f"你连续刷「{focus}」，这篇换个领域避免越刷越窄"

    has_context = bool(profile.goal) or bool(pref_topics) or bool(mastery) or signal_count > 0

    if due_hit:
        reason = f"该复习「{due_hit[0].name}」了，花 2 分钟巩固一下"
    elif goal_hit:
        reason = f"推荐给你，因为你的目标是「{profile.goal}」"
        if missing_hit:
            reason += f"；先补「{missing_hit[0].name}」"
    elif pulse_reason:
        reason = pulse_reason
        if missing_hit:
            reason += f"；先补「{missing_hit[0].name}」"
    elif missing_hit and has_context:
        reason = f"这篇会先补前置「{missing_hit[0].name}」"
    elif started:
        reason = f"你刚接触「{started[0].name}」，这篇帮你补上关键区别"
    elif post.topic in pref_topics:
        reason = f"你常看「{post.topic}」，这篇换个角度讲"
    if post.report_count >= 3 and not due_hit:
        reason = "这篇被多人报告，阅读时请核对来源"
    return round(score, 6), reason


def build_feed(
    db: Session,
    user: User,
    profile: UserProfile,
    prefs: UserPreference | None,
    *,
    topic: str | None = None,
    q: str | None = None,
    cursor: str | None = None,
    limit: int = 12,
    pulse_data: dict | None = None,
) -> tuple[list[dict], str | None]:
    offset, exclude = decode_cursor(cursor)
    limit = max(1, min(24, limit))
    if not cursor:
        exclude = recent_impressions(db, user.id)

    stmt = select(Post).where(
        Post.status == "published",
        or_(Post.visibility == "public", Post.user_id == user.id),
    )
    if topic:
        stmt = stmt.where(Post.topic == topic)
    if q and q.strip():
        needle = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Post.title).like(needle),
                func.lower(Post.summary).like(needle),
                func.lower(Post.body).like(needle),
            )
        )
    candidates = list(db.scalars(stmt).all())
    if topic and not q and not candidates:
        # 该方向还没有内容：退回全部，避免首页空白
        stmt = select(Post).where(
            Post.status == "published",
            or_(Post.visibility == "public", Post.user_id == user.id),
        )
        if q and q.strip():
            needle = f"%{q.strip().lower()}%"
            stmt = stmt.where(
                or_(
                    func.lower(Post.title).like(needle),
                    func.lower(Post.summary).like(needle),
                    func.lower(Post.body).like(needle),
                )
            )
        candidates = list(db.scalars(stmt).all())
        topic_filtered_empty = True
    else:
        topic_filtered_empty = False
    pool = [post for post in candidates if post.id not in exclude]
    if len(pool) < limit:
        exclude = set()
        pool = candidates

    mastery = mastery_map(db, user.id)
    due_ids = due_node_ids(db, user.id)
    nodes_by_post = _post_nodes(db, [post.id for post in pool])
    all_node_ids = {node.id for nodes in nodes_by_post.values() for node in nodes}
    prereq_ids = _prerequisite_ids(db, all_node_ids)
    missing_prereq_ids = {
        node_id
        for node_id in prereq_ids
        if node_id not in mastery or mastery[node_id].score < 60
    }

    scored: list[tuple[float, str, Post, list[KnowledgeNode]]] = []
    for post in pool:
        nodes = nodes_by_post.get(post.id, [])
        weight, reason = rank_post(
            post,
            nodes,
            profile=profile,
            prefs=prefs,
            mastery=mastery,
            due_ids=due_ids,
            missing_prereq_ids=missing_prereq_ids,
            seen=exclude,
            pulse_data=pulse_data,
        )
        scored.append((weight, reason, post, nodes))

    scored.sort(key=lambda item: (-item[0], item[2].id))

    # Topic diversity: do not let a single domain take over a whole batch,
    # but keep enough ranked items for cursor pagination.
    selected: list[tuple[float, str, Post, list[KnowledgeNode]]] = []
    topic_counts: dict[str, int] = {}
    per_topic_cap = 2 if (pulse_data and pulse_data.get("exploration") and not topic) else 4
    for item in scored:
        post_topic = item[2].topic
        if topic_counts.get(post_topic, 0) >= per_topic_cap:
            continue
        selected.append(item)
        topic_counts[post_topic] = topic_counts.get(post_topic, 0) + 1
    if not selected:
        selected = scored

    page = selected[offset : offset + limit]
    if not page and offset > 0:
        return [], None

    author_ids = {post.author_persona_id for _, _, post, _ in page}
    personas = {persona.id: persona for persona in db.scalars(select(AIPersona).where(AIPersona.id.in_(author_ids))).all()}

    reaction_rows = db.execute(
        select(PostReaction.post_id, PostReaction.kind).where(
            PostReaction.user_id == user.id,
            PostReaction.post_id.in_([post.id for _, _, post, _ in page]),
            PostReaction.status == "active",
        )
    ).all()
    reactions = {(post_id, kind) for post_id, kind in reaction_rows}

    items: list[dict] = []
    base_position = offset
    for index, (weight, reason, post, nodes) in enumerate(page):
        items.append(
            {
                "post": post,
                "nodes": nodes,
                "author": personas.get(post.author_persona_id),
                "reason": reason,
                "score": weight,
                "liked": (post.id, "like") in reactions,
                "collected": (post.id, "collect") in reactions,
            }
        )
        db.add(
            FeedImpression(
                user_id=user.id,
                post_id=post.id,
                position=base_position + index,
                reason=reason,
            )
        )
    db.flush()

    has_more = len(selected) >= offset + limit
    next_cursor = encode_cursor(offset + limit, exclude) if has_more else None
    return items, next_cursor


def topic_counts(db: Session, user: User | None = None) -> list[dict]:
    stmt = select(Post.topic, func.count(Post.id)).where(Post.status == "published")
    if user is None:
        stmt = stmt.where(Post.visibility == "public")
    else:
        stmt = stmt.where(or_(Post.visibility == "public", Post.user_id == user.id))
    rows = db.execute(stmt.group_by(Post.topic)).all()
    return [{"topic": topic, "count": count} for topic, count in sorted(rows, key=lambda row: (-row[1], row[0]))]
