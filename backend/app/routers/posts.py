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
    Comment,
    ContentReport,
    Notification,
    Post,
    PostReaction,
    PostSource,
    User,
    UserMastery,
    UserPreference,
    UserProfile,
    new_id,
)
from app.serializers import comment_item, persona_dict, post_detail, user_public
from app.services import ai, learning, personas
from app.services.prompts import get_prompt, render_template
from app.timeutils import iso_utc

router = APIRouter(tags=["posts"])


class ReactionIn(BaseModel):
    kind: Literal["like", "collect"]


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=1000)
    parent_id: str | None = None


class ViewIn(BaseModel):
    progress: float = Field(default=0.0, ge=0.0, le=1.0)


class ReportIn(BaseModel):
    reason: Literal["wrong_source", "factual_error", "outdated", "other"] = "other"
    detail: str = Field(default="", max_length=1000)


def _published_post(db: Session, post_id: str, user: User | None = None) -> Post:
    post = db.get(Post, post_id)
    if post is None or post.status != "published":
        raise HTTPException(status_code=404, detail="帖子不存在")
    if post.visibility == "private" and (user is None or post.user_id != user.id):
        raise HTTPException(status_code=404, detail="帖子不存在")
    return post


def _profile(db: Session, user: User) -> UserProfile:
    profile = db.get(UserProfile, user.id)
    if profile is None:
        raise HTTPException(status_code=500, detail="用户资料缺失")
    return profile


def _prefs(db: Session, user: User) -> UserPreference | None:
    return db.get(UserPreference, user.id)


def _reaction_state(db: Session, user_id: str, post_id: str) -> tuple[bool, bool]:
    rows = db.execute(
        select(PostReaction.kind).where(
            PostReaction.user_id == user_id,
            PostReaction.post_id == post_id,
            PostReaction.status == "active",
        )
    ).all()
    kinds = {row[0] for row in rows}
    return "like" in kinds, "collect" in kinds


def _node_mastery(db: Session, user_id: str, node_ids: list[str]) -> dict[str, dict]:
    if not node_ids:
        return {}
    rows = db.scalars(
        select(UserMastery).where(UserMastery.user_id == user_id, UserMastery.node_id.in_(node_ids))
    ).all()
    return {
        row.node_id: {
            "score": row.score,
            "evidence_level": row.evidence_level,
            "next_review_at": iso_utc(row.next_review_at),
        }
        for row in rows
    }


@router.get("/posts/{post_id}")
def get_post(
    post_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    post = _published_post(db, post_id, user)
    profile = _profile(db, user)
    author = db.get(AIPersona, post.author_persona_id)
    if author is None:
        raise HTTPException(status_code=500, detail="AI 作者缺失")
    nodes = learning.nodes_for_post(db, post.id)
    sources = list(
        db.scalars(select(PostSource).where(PostSource.post_id == post.id).order_by(PostSource.created_at.asc())).all()
    )
    liked, collected = _reaction_state(db, user.id, post.id)
    return post_detail(
        post,
        author,
        nodes,
        sources,
        liked=liked,
        collected=collected,
        mastery=_node_mastery(db, user.id, [node.id for node in nodes]),
    )


@router.post("/posts/{post_id}/reactions")
def toggle_reaction(
    post_id: str,
    payload: ReactionIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    post = _published_post(db, post_id, user)
    profile = _profile(db, user)
    reaction = db.scalar(
        select(PostReaction).where(
            PostReaction.user_id == user.id,
            PostReaction.post_id == post.id,
            PostReaction.kind == payload.kind,
        )
    )
    became_active = False
    if reaction is None:
        reaction = PostReaction(user_id=user.id, post_id=post.id, kind=payload.kind, status="active")
        db.add(reaction)
        became_active = True
    else:
        reaction.status = "inactive" if reaction.status == "active" else "active"
        became_active = reaction.status == "active"
    db.flush()

    if payload.kind == "like":
        post.like_count_real = int(
            db.scalar(
                select(func.count(PostReaction.id)).where(
                    PostReaction.post_id == post.id,
                    PostReaction.kind == "like",
                    PostReaction.status == "active",
                )
            )
            or 0
        )
    if became_active:
        nodes = learning.nodes_for_post(db, post.id)
        learning.record_event(
            db, user, profile, payload.kind, post=post, node=nodes[0] if nodes else None, payload={}
        )
    db.commit()
    liked, collected = _reaction_state(db, user.id, post.id)
    return {
        "active": reaction.status == "active",
        "liked": liked,
        "collected": collected,
        "counts": {
            "likes_ai": post.like_count_ai,
            "likes_real": post.like_count_real,
            "comments_ai": post.comment_count_ai,
            "comments_real": post.comment_count_real,
        },
    }


@router.post("/posts/{post_id}/view")
def record_view(
    post_id: str,
    payload: ViewIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    post = _published_post(db, post_id, user)
    profile = _profile(db, user)
    nodes = learning.nodes_for_post(db, post.id)
    learning.record_event(
        db,
        user,
        profile,
        "view",
        post=post,
        node=nodes[0] if nodes else None,
        payload={"progress": payload.progress},
    )
    db.commit()
    return {"ok": True, "evidence": "interest", "note": "阅读只算兴趣信号，不等于掌握。"}


@router.post("/posts/{post_id}/report")
def report_content(
    post_id: str,
    payload: ReportIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    post = _published_post(db, post_id, user)
    detail = payload.detail.strip()
    report = ContentReport(
        user_id=user.id,
        post_id=post.id,
        reason=payload.reason,
        detail=detail,
        status="open",
    )
    db.add(report)
    post.report_count += 1
    db.commit()
    return {
        "ok": True,
        "report_id": report.id,
        "report_count": post.report_count,
        "note": "报告只对管理员可见；不会自动删除内容。",
    }


def _comment_tree(db: Session, post: Post, user: User) -> list[dict]:
    comments = list(
        db.scalars(select(Comment).where(Comment.post_id == post.id, Comment.status == "active").order_by(Comment.created_at.asc())).all()
    )
    personas = {persona.id: persona for persona in db.scalars(select(AIPersona)).all()}
    user_ids = {comment.user_id for comment in comments if comment.user_id}
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(user_ids))).all()} if user_ids else {}
    profiles = {
        profile.user_id: profile
        for profile in db.scalars(select(UserProfile).where(UserProfile.user_id.in_(user_ids))).all()
    } if user_ids else {}

    items: dict[str, dict] = {}
    for comment in comments:
        if comment.is_ai:
            author = {
                "id": f"ai-{comment.persona_id}",
                "display_name": personas[comment.persona_id].name if comment.persona_id in personas else "AI",
                "avatar_seed": "ai",
                "is_ai": True,
                "is_anonymous": False,
            }
            persona = personas.get(comment.persona_id)
        else:
            account = users.get(comment.user_id or "")
            profile = profiles.get(comment.user_id or "")
            author = user_public(account, profile) if account else {"display_name": "已注销用户", "is_ai": False}
            persona = None
        items[comment.id] = comment_item(comment, author, persona)

    roots: list[dict] = []
    for comment in comments:
        item = items[comment.id]
        if comment.parent_id and comment.parent_id in items:
            items[comment.parent_id]["replies"].append(item)
        else:
            roots.append(item)
    return roots


@router.get("/posts/{post_id}/comments")
def list_comments(
    post_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    post = _published_post(db, post_id, user)
    roots = _comment_tree(db, post, user)
    total = db.scalar(select(func.count(Comment.id)).where(Comment.post_id == post.id, Comment.status == "active"))
    return {
        "comments": roots,
        "total": int(total or 0),
        "counts": {
            "comments_ai": post.comment_count_ai,
            "comments_real": post.comment_count_real,
            "likes_ai": post.like_count_ai,
            "likes_real": post.like_count_real,
        },
    }


@router.post("/posts/{post_id}/comments")
async def create_comment(
    post_id: str,
    payload: CommentIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    post = _published_post(db, post_id, user)
    profile = _profile(db, user)
    body = payload.body.strip()
    if not body:
        raise HTTPException(status_code=400, detail="评论不能为空")

    parent: Comment | None = None
    if payload.parent_id:
        parent = db.get(Comment, payload.parent_id)
        if parent is None or parent.post_id != post.id:
            raise HTTPException(status_code=404, detail="父评论不存在")
        if parent.depth >= 3:
            raise HTTPException(status_code=400, detail="楼太深了，先让 AI 总结一下吧")
        depth = parent.depth + 1
        root_id = parent.root_id or parent.id
    else:
        depth = 0
        root_id = new_id()

    comment = Comment(
        id=root_id if depth == 0 else new_id(),
        post_id=post.id,
        user_id=user.id,
        parent_id=parent.id if parent else None,
        root_id=root_id,
        depth=depth,
        body=body,
        is_ai=False,
        provider="",
        model="",
        status="active",
    )
    db.add(comment)
    db.flush()
    post.comment_count_real += 1
    nodes = learning.nodes_for_post(db, post.id)
    learning.record_event(
        db,
        user,
        profile,
        "comment",
        post=post,
        node=nodes[0] if nodes else None,
        payload={"comment_id": comment.id, "mentions": list(personas.extract_mentions(body, []))},
    )

    all_personas = list(db.scalars(select(AIPersona).where(AIPersona.enabled.is_(True))).all())
    author_persona = db.get(AIPersona, post.author_persona_id)
    replies, result = await personas.generate_replies(
        db,
        post,
        nodes,
        body,
        _prefs(db, user),
        user.id,
        all_personas,
        author_persona=author_persona,
    )

    ai_comments: list[Comment] = []
    for reply in replies:
        ai_comment = Comment(
            post_id=post.id,
            user_id=None,
            parent_id=comment.id,
            root_id=root_id,
            depth=depth + 1,
            body=reply["body"],
            is_ai=True,
            persona_id=reply["persona"].id,
            provider=result.provider,
            model=result.model,
            status="active",
        )
        db.add(ai_comment)
        ai_comments.append(ai_comment)
    post.comment_count_ai += len(ai_comments)
    personas.touch_memories(db, user.id, post, nodes, replies)
    personas.touch_relationships(db, user.id, post, replies)

    if ai_comments:
        db.add(
            Notification(
                user_id=user.id,
                type="ai_reply",
                title="AI 人格回复了你的评论",
                body=f"{'、'.join(reply['persona'].name for reply in replies)} 参与了讨论：{ai_comments[0].body[:80]}",
                link=f"/post/{post.id}",
            )
        )
    db.commit()

    user_author = user_public(user, profile)
    created = comment_item(comment, user_author, None)
    ai_items = [
        comment_item(ai_comment, {"display_name": reply["persona"].name, "is_ai": True, "avatar_seed": "ai"}, reply["persona"])
        for ai_comment, reply in zip(ai_comments, replies)
    ]
    return {"comment": created, "ai_replies": ai_items, "ai_mode": result.provider}


@router.post("/posts/{post_id}/comments/summary")
async def summarize_discussion(
    post_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    post = _published_post(db, post_id, user)
    comments = list(
        db.scalars(
            select(Comment)
            .where(Comment.post_id == post.id, Comment.status == "active")
            .order_by(Comment.created_at.desc())
            .limit(8)
        ).all()
    )
    if len(comments) < 2:
        raise HTTPException(status_code=400, detail="讨论还不够多，先发一条评论吧")

    transcript = "\n".join(
        f"- {'AI' if comment.is_ai else '用户'}: {comment.body[:200]}" for comment in reversed(comments)
    )
    prompt = get_prompt(db, "discussion_summary")
    provider = ai.resolve_provider()
    result: ai.AIResult | None = None
    text = ""
    if not provider.offline and not ai.budget_exceeded(db):
        variables = {
            "post_title": post.title,
            "core_points": "；".join(str(item) for item in (post.core_points or [])),
            "transcript": transcript,
        }
        content = render_template(prompt.body, variables) if prompt else transcript
        messages = [
            {"role": "system", "content": "你是刷学的 AI 讨论总结器。"},
            {"role": "user", "content": content},
        ]
        result = await ai.chat("explain", messages, user_id=user.id)
        if result.success and len(result.text.strip()) > 40:
            text = result.text.strip()
        if result is not None:
            ai.log_result(db, result, user_id=user.id, prompt_key="discussion_summary", prompt_version=prompt.version if prompt else "")

    if not text:
        text = personas.offline_summary(post, [comment.body for comment in comments])
        result = ai.offline_result("explain", text)
        ai.log_result(db, result, user_id=user.id, prompt_key="discussion_summary", prompt_version=prompt.version if prompt else "")

    teacher = db.scalar(select(AIPersona).where(AIPersona.key == "teacher"))
    if teacher is None:
        raise HTTPException(status_code=500, detail="AI 人格缺失")
    topic_root = comments[-1].root_id or comments[-1].id
    summary = Comment(
        post_id=post.id,
        user_id=None,
        parent_id=None,
        root_id=None,
        depth=0,
        body=text,
        is_ai=True,
        persona_id=teacher.id,
        provider=result.provider if result else "offline-engine",
        model=result.model if result else "offline-rules",
        status="active",
    )
    db.add(summary)
    db.flush()
    summary.root_id = summary.id
    post.comment_count_ai += 1
    personas.touch_memories(db, user.id, post, learning.nodes_for_post(db, post.id), [{"persona": teacher}])
    db.commit()
    return {
        "comment": comment_item(
            summary,
            {"display_name": teacher.name, "is_ai": True, "avatar_seed": "ai"},
            teacher,
        ),
        "reference_root": topic_root,
    }


@router.post("/posts/{post_id}/ai-dialogue")
async def ai_dialogue(
    post_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Let two AI personas talk to each other around this post (AI-labelled)."""
    post = _published_post(db, post_id, user)
    nodes = learning.nodes_for_post(db, post.id)
    all_personas = list(db.scalars(select(AIPersona).where(AIPersona.enabled.is_(True))).all())
    prefs = _prefs(db, user)
    author = db.get(AIPersona, post.author_persona_id)
    chosen = personas.choose_personas(
        all_personas,
        prefs,
        post,
        "（想听听你们互相怎么看这个知识点）",
        limit=2,
        author_persona=author,
    )
    if len(chosen) < 2:
        for persona in all_personas:
            if persona not in chosen:
                chosen.append(persona)
            if len(chosen) >= 2:
                break
    replies, result = await personas.generate_replies(
        db,
        post,
        nodes,
        "（AI 互相聊：围绕这篇的知识点，彼此接一句话，不要机械互夸）",
        prefs,
        user.id,
        all_personas,
        author_persona=author,
    )
    if len(replies) < 2:
        raise HTTPException(status_code=400, detail="没有足够的人格进行对话")

    root_id = new_id()
    first = replies[0]
    second = replies[1]
    root = Comment(
        id=root_id,
        post_id=post.id,
        user_id=None,
        parent_id=None,
        root_id=root_id,
        depth=0,
        body=first["body"],
        is_ai=True,
        persona_id=first["persona"].id,
        provider=result.provider,
        model=result.model,
        status="active",
    )
    child = Comment(
        post_id=post.id,
        user_id=None,
        parent_id=root_id,
        root_id=root_id,
        depth=1,
        body=second["body"],
        is_ai=True,
        persona_id=second["persona"].id,
        provider=result.provider,
        model=result.model,
        status="active",
    )
    db.add(root)
    db.add(child)
    db.flush()
    post.comment_count_ai += 2
    personas.touch_memories(db, user.id, post, nodes, [first, second])
    personas.touch_relationships(db, user.id, post, [first, second])
    db.commit()

    root_item = comment_item(
        root,
        {"display_name": first["persona"].name, "is_ai": True, "avatar_seed": "ai"},
        first["persona"],
    )
    child_item = comment_item(
        child,
        {"display_name": second["persona"].name, "is_ai": True, "avatar_seed": "ai"},
        second["persona"],
    )
    root_item["replies"] = [child_item]
    return {"comment": root_item, "ai_mode": result.provider}


@router.get("/personas")
def list_personas(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    all_personas = list(db.scalars(select(AIPersona).where(AIPersona.enabled.is_(True))).all())
    prefs = _prefs(db, user)
    settings = (prefs.persona_settings or {}) if prefs else {}
    items = []
    for persona in all_personas:
        override = settings.get(persona.key)
        enabled = override.get("enabled", True) if isinstance(override, dict) else override is not False
        items.append({**persona_dict(persona), "enabled": enabled, "memory": personas.memory_payload(db, user.id, persona.id)})
    return {
        "personas": items,
        "tone": (db.get(UserProfile, user.id).ai_tone if db.get(UserProfile, user.id) else "mix"),
        "relationships": personas.relationships_payload(db, user.id, all_personas),
    }
