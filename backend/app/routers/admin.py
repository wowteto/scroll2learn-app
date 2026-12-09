from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_admin
from app.models import (
    AIGenerationLog,
    AIPersona,
    Comment,
    ContentReport,
    LearningEvent,
    Post,
    PostSource,
    PromptTemplate,
    User,
)
from app.services import ai, search, source_verifier
from app.services.learning import now_utc
from app.services.prompts import get_prompt, upsert_prompt_templates
from app.timeutils import iso_utc

router = APIRouter(prefix="/admin", tags=["admin"])


class PromptUpdate(BaseModel):
    version: str = Field(min_length=1, max_length=20)
    body: str = Field(min_length=20, max_length=20000)
    title: str | None = None
    enabled: bool = True


class VerifySourcesIn(BaseModel):
    post_id: str | None = None


@router.get("/stats")
def stats(
    days: int = 7,
    _admin=Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    days = max(1, min(30, days))
    since = now_utc() - timedelta(days=days)
    users = db.scalar(select(func.count(User.id)))
    posts = db.scalar(select(func.count(Post.id)))
    comments = db.scalar(select(func.count(Comment.id)))
    events = db.scalar(select(func.count(LearningEvent.id)))
    logs = list(
        db.scalars(select(AIGenerationLog).where(AIGenerationLog.created_at >= since)).all()
    )
    cost = sum(log.cost_usd for log in logs)
    tokens_in = sum(log.tokens_in for log in logs)
    tokens_out = sum(log.tokens_out for log in logs)
    success = sum(1 for log in logs if log.success)
    by_task: dict[str, dict] = {}
    for log in logs:
        bucket = by_task.setdefault(log.task, {"calls": 0, "cost_usd": 0.0, "tokens": 0})
        bucket["calls"] += 1
        bucket["cost_usd"] = round(bucket["cost_usd"] + log.cost_usd, 6)
        bucket["tokens"] += log.tokens_in + log.tokens_out
    provider = ai.resolve_provider()
    return {
        "window_days": days,
        "counts": {
            "users": int(users or 0),
            "posts": int(posts or 0),
            "comments": int(comments or 0),
            "learning_events": int(events or 0),
            "ai_calls": len(logs),
            "open_reports": int(
                db.scalar(select(func.count(ContentReport.id)).where(ContentReport.status == "open")) or 0
            ),
        },
        "ai": {
            "provider": provider.name,
            "model": provider.model,
            "offline": provider.offline,
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "cost_usd": round(cost, 6),
            "success_rate": round(success / len(logs), 3) if logs else 0.0,
            "daily_cost_usd": round(ai.daily_cost(db), 6),
            "daily_budget_usd": ai.settings.ai_daily_budget_usd,
            "by_task": by_task,
        },
    }


@router.get("/logs")
def logs(
    limit: int = 50,
    _admin=Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    limit = max(1, min(200, limit))
    rows = list(
        db.scalars(select(AIGenerationLog).order_by(AIGenerationLog.created_at.desc()).limit(limit)).all()
    )
    return {
        "items": [
            {
                "id": row.id,
                "task": row.task,
                "provider": row.provider,
                "model": row.model,
                "prompt_version": row.prompt_version,
                "tokens_in": row.tokens_in,
                "tokens_out": row.tokens_out,
                "latency_ms": row.latency_ms,
                "cost_usd": row.cost_usd,
                "success": row.success,
                "error": row.error,
                "created_at": iso_utc(row.created_at),
            }
            for row in rows
        ]
    }


@router.post("/sources/verify")
async def verify_sources(
    payload: VerifySourcesIn,
    _admin=Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    result = await source_verifier.verify_sources(db, payload.post_id)
    db.commit()
    return result


@router.get("/sources/search")
async def search_sources(
    q: str,
    limit: int = 5,
    _admin=Depends(require_admin),
) -> dict:
    try:
        results = await search.search_web(q, limit=max(1, min(10, limit)))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "provider": ai.settings.search_provider,
        "query": q,
        "results": [item.to_dict() for item in results],
        "note": "搜索结果来自联网 Provider；链接可访问不等于事实正确。",
    }


@router.get("/reports")
def list_reports(_admin=Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    rows = list(
        db.scalars(select(ContentReport).order_by(ContentReport.created_at.desc()).limit(50)).all()
    )
    post_ids = {row.post_id for row in rows}
    posts = {post.id: post for post in db.scalars(select(Post).where(Post.id.in_(post_ids))).all()} if post_ids else {}
    open_count = db.scalar(select(func.count(ContentReport.id)).where(ContentReport.status == "open"))
    return {
        "open": int(open_count or 0),
        "items": [
            {
                "id": row.id,
                "post_id": row.post_id,
                "post_title": posts[row.post_id].title if row.post_id in posts else "",
                "reason": row.reason,
                "detail": row.detail,
                "status": row.status,
                "created_at": iso_utc(row.created_at),
            }
            for row in rows
        ],
    }


@router.post("/reports/{report_id}/resolve")
def resolve_report(
    report_id: str,
    _admin=Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    row = db.get(ContentReport, report_id)
    if row is None:
        raise HTTPException(status_code=404, detail="报告不存在")
    row.status = "resolved"
    db.commit()
    return {"ok": True}


@router.get("/prompts")
def list_prompts(_admin=Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    rows = list(
        db.scalars(select(PromptTemplate).order_by(PromptTemplate.key.asc(), PromptTemplate.created_at.desc())).all()
    )
    return {
        "items": [
            {
                "id": row.id,
                "key": row.key,
                "version": row.version,
                "title": row.title,
                "body": row.body,
                "variables": row.variables,
                "model_task": row.model_task,
                "enabled": row.enabled,
                "created_at": iso_utc(row.created_at),
            }
            for row in rows
        ]
    }


@router.put("/prompts/{key}")
def update_prompt(
    key: str,
    payload: PromptUpdate,
    _admin=Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    existing = db.scalar(
        select(PromptTemplate).where(PromptTemplate.key == key, PromptTemplate.version == payload.version)
    )
    if existing is None:
        base = get_prompt(db, key)
        if base is None:
            raise HTTPException(status_code=404, detail="Prompt 不存在")
        row = PromptTemplate(
            key=key,
            version=payload.version,
            title=payload.title or base.title,
            body=payload.body,
            variables=base.variables,
            model_task=base.model_task,
            enabled=payload.enabled,
        )
        db.add(row)
    else:
        existing.body = payload.body
        existing.enabled = payload.enabled
        if payload.title:
            existing.title = payload.title
    db.commit()
    return {"ok": True, "key": key, "version": payload.version}


@router.get("/personas")
def personas(_admin=Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    rows = list(db.scalars(select(AIPersona).order_by(AIPersona.key.asc())).all())
    return {
        "items": [
            {
                "key": row.key,
                "name": row.name,
                "emoji": row.emoji,
                "style": row.style,
                "enabled": row.enabled,
            }
            for row in rows
        ]
    }
