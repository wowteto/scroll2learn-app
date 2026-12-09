from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import User, UserPreference, UserProfile
from app.serializers import post_card, user_public
from app.services import ai, pulse, recommender

router = APIRouter(tags=["feed"])


class SignalItem(BaseModel):
    post_id: str
    visible_ms: int = 0
    max_ratio: float = 0.0
    opened: bool = False
    position: int = 0
    scroll_speed: float = 0.0


class SignalBatch(BaseModel):
    items: list[SignalItem] = Field(default_factory=list, max_length=50)
    session_id: str = Field(default="", max_length=64)


def _profile(db: Session, user: User) -> UserProfile:
    profile = db.get(UserProfile, user.id)
    if profile is None:
        raise HTTPException(status_code=500, detail="用户资料缺失")
    return profile


@router.get("/feed")
def get_feed(
    cursor: str | None = None,
    limit: int = Query(default=12, ge=1, le=24),
    topic: str | None = None,
    q: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    profile = _profile(db, user)
    prefs = db.get(UserPreference, user.id)
    if topic and prefs is not None and prefs.active_topic != topic:
        prefs.active_topic = topic
        prefs.topics = list(dict.fromkeys([*(prefs.topics or []), topic]))
    effective_topic = topic or (prefs.active_topic if prefs else None)
    pulse_data = pulse.read_pulse(db, user, profile)
    items, next_cursor = recommender.build_feed(
        db,
        user,
        profile,
        prefs,
        topic=effective_topic,
        q=q,
        cursor=cursor,
        limit=limit,
        pulse_data=pulse_data,
    )
    db.commit()
    provider = ai.resolve_provider()
    cards = []
    for item in items:
        if item["author"] is None:
            continue
        cards.append(
            post_card(
                item["post"],
                item["author"],
                item["nodes"],
                reason=item["reason"],
                liked=item["liked"],
                collected=item["collected"],
            )
        )
    return {
        "items": cards,
        "next_cursor": next_cursor,
        "topics": recommender.topic_counts(db, user),
        "ai": {
            "provider": provider.name,
            "offline": provider.offline,
            "label": "离线引擎" if provider.offline else "AI 在线",
        },
        "pulse": pulse_data,
        "active_topic": prefs.active_topic if prefs else None,
        "user": user_public(user, profile),
    }


@router.post("/feed/signals")
def record_feed_signals(
    payload: SignalBatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    profile = _profile(db, user)
    recorded, ignored = pulse.record_signals(db, user, profile, payload.items, payload.session_id)
    latest = pulse.read_pulse(db, user, profile)
    db.commit()
    return {
        "recorded": recorded,
        "ignored": ignored,
        "pulse": latest,
        "hint": latest.get("hint", ""),
    }


@router.get("/feed/pulse")
def get_pulse(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    profile = _profile(db, user)
    latest = pulse.read_pulse(db, user, profile)
    db.commit()
    return {"pulse": latest}


@router.get("/topics")
def topics(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return {"topics": recommender.topic_counts(db, user)}
