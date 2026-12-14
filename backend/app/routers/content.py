"""AI content generation: create cards from the configured model, no seed needed."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import AIPersona, KnowledgeNode, Post, PostKnowledge, PostSource, User, UserPreference, new_id
from app.services import ai
from app.services.prompts import get_prompt, render_template

router = APIRouter(prefix="/content", tags=["content"])


class GenerateIn(BaseModel):
    topic: str = Field(min_length=1, max_length=120)
    count: int = Field(default=3, ge=1, le=5)


def _parse_post(text: str, topic: str) -> dict:
    data = ai.parse_json_object(text)
    title = str(data.get("title") or "").strip()
    summary = str(data.get("summary") or "").strip()
    body = str(data.get("body") or "").strip()
    if len(title) < 5 or len(summary) < 5 or len(body) < 40:
        raise ValueError("模型返回的卡片字段不完整")
    return {
        "title": title[:200],
        "summary": summary[:1000],
        "body": body[:20000],
        "learn_goal": str(data.get("learn_goal") or f"理解 {topic}")[:500],
        "core_points": [str(item)[:200] for item in (data.get("core_points") or [])][:8],
        "prerequisites": [str(item)[:200] for item in (data.get("prerequisites") or [])][:8],
        "discussion_question": str(data.get("discussion_question") or f"你怎么理解 {topic}？")[:500],
        "sources": [
            {"title": str(item.get("title") or "")[:200], "url": str(item.get("url") or "")[:500], "publisher": str(item.get("publisher") or "")[:120]}
            for item in (data.get("sources") or [])
            if isinstance(item, dict) and str(item.get("url") or "").startswith(("http://", "https://"))
        ][:5],
    }


@router.post("/generate")
async def generate_cards(
    payload: GenerateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    provider = ai.resolve_provider()
    if provider.offline:
        raise HTTPException(status_code=503, detail="还没有可用的模型 Key，先在 /setup 配置 Provider")

    nodes = list(
        db.scalars(
            select(KnowledgeNode)
            .where(KnowledgeNode.status == "published", KnowledgeNode.domain == payload.topic[:64])
            .order_by(KnowledgeNode.difficulty, KnowledgeNode.slug)
            .limit(6)
        ).all()
    )
    if not nodes:
        nodes = list(
            db.scalars(
                select(KnowledgeNode)
                .where(KnowledgeNode.status == "published")
                .order_by(KnowledgeNode.difficulty, KnowledgeNode.slug)
                .limit(6)
            ).all()
        )
    persona = db.scalar(select(AIPersona).where(AIPersona.enabled.is_(True)).order_by(AIPersona.key))
    if persona is None:
        raise HTTPException(status_code=400, detail="没有人格可用")

    prompt = get_prompt(db, "post_generate")
    created: list[dict] = []
    errors: list[str] = []
    for index in range(payload.count):
        node = nodes[index % len(nodes)] if nodes else None
        topic = payload.topic if node is None else f"{payload.topic}（知识点：{node.name}）"
        variables = {
            "topic": topic,
            "difficulty": str(node.difficulty if node else 2),
            "post_type": "EXPLAIN",
            "persona": persona.name,
            "learn_goal": f"理解 {payload.topic}",
        }
        body = render_template(prompt.body, variables) if prompt else f"写一张关于 {payload.topic} 的卡片"
        messages = [
            {"role": "system", "content": "你是刷学的内容引擎，只输出 JSON。"},
            {"role": "user", "content": body},
        ]
        result = await ai.chat("post", messages, json_mode=True, user_id=user.id)
        if not result.success:
            errors.append(result.error or "生成失败")
            continue
        try:
            data = _parse_post(result.text, payload.topic)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        post = Post(
            id=new_id(),
            author_persona_id=persona.id,
            visibility="public",
            type="EXPLAIN",
            title=data["title"],
            body=data["body"],
            summary=data["summary"],
            cover={},
            topic=payload.topic[:64],
            domain=(node.domain if node else payload.topic)[:64],
            difficulty=node.difficulty if node else 2,
            learn_goal=data["learn_goal"],
            core_points=data["core_points"] or [data["summary"][:120]],
            prerequisites=data["prerequisites"],
            discussion_question=data["discussion_question"],
            ai_generated=True,
            provider=result.provider[:32],
            model=(result.model or "model")[:64],
            quality_score=0.85,
            status="published",
        )
        db.add(post)
        db.flush()
        if node is not None:
            db.add(PostKnowledge(id=new_id(), post_id=post.id, node_id=node.id))
        for source in data["sources"]:
            db.add(
                PostSource(
                    id=new_id(),
                    post_id=post.id,
                    title=source["title"] or source["url"][:200],
                    url=source["url"],
                    publisher=source["publisher"],
                    credibility="reference",
                    verification_status="unverified",
                )
            )
        created.append({"id": post.id, "title": post.title})
        ai.log_result(db, result, user_id=user.id, prompt_key="post_generate", prompt_version=prompt.version if prompt else "")
    prefs = db.get(UserPreference, user.id)
    if prefs is None:
        prefs = UserPreference(user_id=user.id, topics=[], persona_settings={}, notification_settings={}, theme="system")
        db.add(prefs)
    prefs.active_topic = payload.topic[:64]
    prefs.topics = list(dict.fromkeys([*(prefs.topics or []), payload.topic[:64]]))
    db.commit()
    if not created:
        raise HTTPException(status_code=502, detail=f"生成失败：{errors[0] if errors else '模型没有返回可用内容'}")
    return {"created": created, "count": len(created), "errors": errors[:3], "provider": provider.name}
