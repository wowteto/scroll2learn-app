from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
from app.deps import get_current_user
from app.local_settings import public_view as local_settings_view
from app.models import AIPersona, Comment, Notification, Post, User, UserPreference, new_id
from app.serializers import persona_dict
from app.services import ai, learning, personas
from app.services.prompts import get_prompt, render_template

router = APIRouter(prefix="/ai", tags=["ai"])


class StreamIn(BaseModel):
    post_id: str
    body: str = Field(min_length=1, max_length=1000)
    parent_id: str | None = None
    persona_key: str | None = None


def _sse(data: dict) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.get("/status")
def status() -> dict:
    provider = ai.resolve_provider()
    has_local = bool(local_settings_view()["providers"])
    return {
        "provider": provider.name,
        "kind": provider.kind,
        "label": provider.label,
        "model": provider.model,
        "offline": provider.offline,
        "note": provider.note,
        "source": "local" if has_local else ("env" if not provider.offline else "none"),
        "daily_budget_usd": ai.settings.ai_daily_budget_usd,
    }


@router.post("/stream-comment")
async def stream_comment(
    payload: StreamIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = db.get(Post, payload.post_id)
    if post is None or post.status != "published":
        raise HTTPException(status_code=404, detail="帖子不存在")
    parent = db.get(Comment, payload.parent_id) if payload.parent_id else None
    if parent is not None and (parent.post_id != post.id or parent.depth >= 4):
        raise HTTPException(status_code=400, detail="父评论无效")

    nodes = learning.nodes_for_post(db, post.id)
    all_personas = list(db.scalars(select(AIPersona).where(AIPersona.enabled.is_(True))).all())
    prefs = db.get(UserPreference, user.id)
    author_persona = db.get(AIPersona, post.author_persona_id)
    chosen = personas.choose_personas(all_personas, prefs, post, payload.body, limit=3, author_persona=author_persona)
    if payload.persona_key:
        picked = next((item for item in all_personas if item.key == payload.persona_key), None)
        if picked is None:
            raise HTTPException(status_code=400, detail="人格不存在")
        chosen = [picked]
    if not chosen:
        raise HTTPException(status_code=500, detail="没有可用人格")
    persona = chosen[0]

    prompt = get_prompt(db, "comment_reply")
    provider = ai.resolve_provider()
    user_id = user.id
    body_text = payload.body
    parent_id = parent.id if parent else None
    post_id = post.id
    root_id = (parent.root_id or parent.id) if parent else None
    depth = (parent.depth + 1) if parent else 0

    messages: list[dict] = []
    if not provider.offline and not ai.budget_exceeded(db):
        variables = {
            "post_title": post.title,
            "post_summary": post.summary,
            "core_points": "；".join(str(item) for item in (post.core_points or [])),
            "sources": "以帖子来源为准",
            "user_comment": body_text,
            "personas": f"{persona.key}={persona.name}",
            "tone": "轻松但严谨",
            "persona_memory": personas.memory_prompt(db, user_id, [persona]),
        }
        content = render_template(prompt.body, variables) if prompt else body_text
        messages = [
            {"role": "system", "content": f"你是刷学的 AI 人格「{persona.name}」，只输出该人格的一段中文回复。"},
            {"role": "user", "content": content},
        ]

    async def event_stream():
        collected = ""
        used_provider = "offline-engine"
        used_model = "offline-rules"
        if messages:
            try:
                async for delta in ai.stream_chat("debate", messages):
                    collected += delta
                    yield _sse({"delta": delta})
                    used_provider = provider.name
                    used_model = provider.model
            except Exception:  # streaming failure must fall back, not crash
                collected = ""

        if not collected.strip():
            fallback = personas.offline_replies(post, nodes, body_text, [persona])[0]["body"]
            collected = fallback
            for index in range(0, len(fallback), 14):
                chunk = fallback[index : index + 14]
                yield _sse({"delta": chunk})
                await asyncio.sleep(0.025)

        with SessionLocal() as write_db:
            root = root_id or new_id()
            comment = Comment(
                id=root if parent is None else new_id(),
                post_id=post_id,
                user_id=None,
                parent_id=parent_id,
                root_id=root,
                depth=depth,
                body=collected.strip(),
                is_ai=True,
                persona_id=persona.id,
                provider=used_provider,
                model=used_model,
                status="active",
            )
            write_db.add(comment)
            write_db.flush()
            live_post = write_db.get(Post, post_id)
            if live_post is not None:
                live_post.comment_count_ai += 1
            if live_post is not None:
                personas.touch_memories(write_db, user_id, live_post, nodes, [{"persona": persona}])
            write_db.add(
                Notification(
                    user_id=user_id,
                    type="ai_reply",
                    title=f"{persona.name} 回复了你的讨论",
                    body=collected.strip()[:90],
                    link=f"/post/{post_id}",
                )
            )
            write_db.commit()
            token_in = ai.estimate_tokens(body_text)
            token_out = ai.estimate_tokens(collected)
            result = ai.AIResult(
                task="debate",
                text=collected,
                provider=used_provider,
                model=used_model,
                tokens_in=token_in,
                tokens_out=token_out,
                latency_ms=0,
                cost_usd=ai.estimate_cost(used_model, token_in, token_out) if used_provider != "offline-engine" else 0.0,
                success=True,
            )
            ai.log_result(write_db, result, user_id=user_id, prompt_key="comment_reply", prompt_version=prompt.version if prompt else "")
            write_db.commit()
            done = {
                "done": True,
                "comment_id": comment.id,
                "persona": persona_dict(persona),
                "provider": used_provider,
                "model": used_model,
            }
        yield _sse(done)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
