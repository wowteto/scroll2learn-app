from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import Notification, User
from app.services.learning import create_review_notifications, now_utc
from app.timeutils import iso_utc

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    create_review_notifications(db, user.id)
    db.flush()
    rows = list(
        db.scalars(
            select(Notification)
            .where(Notification.user_id == user.id)
            .order_by(Notification.created_at.desc())
            .limit(50)
        ).all()
    )
    unread = db.scalar(
        select(func.count(Notification.id)).where(
            Notification.user_id == user.id, Notification.read_at.is_(None)
        )
    )
    db.commit()
    return {
        "items": [
            {
                "id": row.id,
                "type": row.type,
                "title": row.title,
                "body": row.body,
                "link": row.link,
                "read": row.read_at is not None,
                "created_at": iso_utc(row.created_at),
            }
            for row in rows
        ],
        "unread": int(unread or 0),
    }


@router.post("/{notification_id}/read")
def mark_read(
    notification_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    row = db.get(Notification, notification_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="通知不存在")
    if row.read_at is None:
        row.read_at = now_utc()
        db.commit()
    return {"ok": True}


@router.post("/read-all")
def mark_all_read(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    rows = list(
        db.scalars(
            select(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))
        ).all()
    )
    for row in rows:
        row.read_at = now_utc()
    db.commit()
    return {"ok": True, "updated": len(rows)}
