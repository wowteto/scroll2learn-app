"""User-visible long-term memory: what the AI remembers, and how to forget it."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import User
from app.services import memory

router = APIRouter(prefix="/memory", tags=["memory"])


@router.get("")
def read_memory(
    limit: int = Query(default=50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    db.commit()
    return {
        "model": memory.model_payload(db, user.id),
        "events": memory.events_payload(db, user.id, limit=limit),
        "note": "这些记忆只属于你，按 user_id 隔离；删除后 AI 不会再引用。",
    }


@router.delete("/{event_id}")
def delete_memory(
    event_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    ok = memory.delete_event(db, user.id, event_id)
    if not ok:
        raise HTTPException(status_code=404, detail="这条记忆不存在")
    memory.consolidate(db, user.id)
    db.commit()
    return {"ok": True, "model": memory.model_payload(db, user.id)}


@router.post("/forget")
def forget_everything(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    removed = memory.forget_all(db, user.id)
    db.commit()
    return {"ok": True, "removed": removed, "model": memory.model_payload(db, user.id)}


@router.post("/consolidate")
def consolidate_now(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    model = memory.consolidate(db, user.id)
    db.commit()
    return {"ok": True, "model": memory.model_payload(db, user.id), "events": model.event_count}
