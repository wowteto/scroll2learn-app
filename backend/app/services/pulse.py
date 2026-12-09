"""Scroll behavior -> explainable learning pulse.

Important: scrolling is interest/engagement evidence only. It never changes
knowledge mastery; mastery still comes from quizzes, explanations and reviews.
"""

from __future__ import annotations

from statistics import median

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import FeedSignal, Post, User, UserPulse, UserProfile

ACTION_WEIGHTS = {
    "tap": 5.0,
    "deep": 4.0,
    "skim": 1.5,
    "skip": -1.5,
    "quick_skip": -2.5,
}
PACE_LABELS = {"fast": "刷得偏快", "balanced": "正常节奏", "deep": "慢慢看"}
LEVEL_TARGET = {"beginner": 1, "intermediate": 2, "advanced": 3}
WINDOW = 60
CONFIDENCE_LOW = 3
CONFIDENCE_MEDIUM = 8

# Tunable behavior thresholds, kept in one place for product experiments.
DEEP_MS = 20000
SKIM_MS = 5000
QUICK_SKIP_MS = 1500
QUICK_SKIP_RATIO = 0.25
QUICK_SKIP_SPEED = 400
FAST_PACE_MS = 4000
DEEP_PACE_MS = 12000


def classify_action(visible_ms: int, max_ratio: float, opened: bool, scroll_speed: float = 0.0) -> str:
    if opened:
        return "tap"
    if visible_ms >= DEEP_MS and max_ratio >= 0.5:
        return "deep"
    if visible_ms >= SKIM_MS:
        return "skim"
    if visible_ms < QUICK_SKIP_MS and (max_ratio < QUICK_SKIP_RATIO or scroll_speed > QUICK_SKIP_SPEED):
        return "quick_skip"
    return "skip"


def _empty_pulse(profile: UserProfile | None) -> dict:
    base = LEVEL_TARGET.get(profile.level if profile else "beginner", 1)
    return {
        "focus_topic": "",
        "pace": "balanced",
        "pace_label": PACE_LABELS["balanced"],
        "difficulty_target": base,
        "difficulty_base": base,
        "signal_count": 0,
        "skip_count": 0,
        "deep_count": 0,
        "exploration": False,
        "summary": "还没刷动样本。先从你的停留、划走和点开里学习；停留只算兴趣，不算掌握。",
        "interests": {},
        "type_affinity": {},
        "confidence": "low",
        "hint": "再刷几篇，我就能看出你的偏好",
        "mastery_note": "停留只算兴趣，掌握仍来自测验/解释/复习",
    }


def pulse_to_dict(pulse: UserPulse | None, profile: UserProfile | None) -> dict:
    if pulse is None or pulse.signal_count <= 0:
        return _empty_pulse(profile)
    base = LEVEL_TARGET.get(profile.level if profile else "beginner", 1)
    if pulse.exploration:
        hint = f"下一批会混入「{pulse.focus_topic or '其他领域'}」之外的主题"
    elif pulse.difficulty_target < base:
        hint = f"下一批难度降到 {pulse.difficulty_target} 星，先补基础"
    elif pulse.difficulty_target > base:
        hint = f"下一批难度升到 {pulse.difficulty_target} 星，加一点挑战"
    else:
        hint = "下一批维持当前难度"
    return {
        "focus_topic": pulse.focus_topic,
        "pace": pulse.pace,
        "pace_label": PACE_LABELS.get(pulse.pace, PACE_LABELS["balanced"]),
        "difficulty_target": pulse.difficulty_target,
        "difficulty_base": base,
        "signal_count": pulse.signal_count,
        "skip_count": pulse.skip_count,
        "deep_count": pulse.deep_count,
        "exploration": pulse.exploration,
        "summary": pulse.summary,
        "interests": pulse.interests or {},
        "type_affinity": pulse.type_affinity or {},
        "confidence": pulse.confidence,
        "hint": hint,
        "mastery_note": "停留只算兴趣，掌握仍来自测验/解释/复习",
    }


def read_pulse(db: Session, user: User, profile: UserProfile | None) -> dict:
    pulse = db.get(UserPulse, user.id)
    if pulse is not None:
        return pulse_to_dict(pulse, profile)
    signal_count = db.scalar(
        select(func.count(FeedSignal.id)).where(FeedSignal.user_id == user.id)
    )
    if signal_count:
        pulse = recompute_pulse(db, user, profile)
        db.flush()
        return pulse_to_dict(pulse, profile)
    return _empty_pulse(profile)


def record_signals(
    db: Session,
    user: User,
    profile: UserProfile | None,
    items: list,
    session_id: str = "",
) -> tuple[int, int]:
    """Persist valid signals. Invalid/foreign post ids are ignored, not fatal."""
    post_ids = {item.post_id for item in items}
    posts = {
        post.id: post
        for post in db.scalars(
            select(Post).where(Post.id.in_(post_ids), Post.status == "published")
        ).all()
    } if post_ids else {}
    recorded = 0
    ignored = 0
    for item in items:
        post = posts.get(item.post_id)
        if post is None:
            ignored += 1
            continue
        if int(item.visible_ms) < 0 or float(item.max_ratio) < 0.0 or float(item.max_ratio) > 1.0:
            ignored += 1
            continue
        observed_ms = min(1_800_000, int(item.visible_ms))
        ratio = float(item.max_ratio)
        speed = max(0.0, min(100000.0, float(item.scroll_speed)))
        action = classify_action(observed_ms, ratio, bool(item.opened), speed)
        db.add(
            FeedSignal(
                user_id=user.id,
                post_id=post.id,
                session_id=(session_id or "")[:64],
                position=max(0, min(9999, int(item.position))),
                visible_ms=observed_ms,
                max_ratio=ratio,
                scroll_speed=speed,
                opened=bool(item.opened),
                action=action,
            )
        )
        recorded += 1
    db.flush()
    recompute_pulse(db, user, profile)
    db.flush()
    return recorded, ignored


def recompute_pulse(db: Session, user: User, profile: UserProfile | None) -> UserPulse:
    rows = db.execute(
        select(FeedSignal, Post)
        .join(Post, Post.id == FeedSignal.post_id)
        .where(FeedSignal.user_id == user.id)
        .order_by(FeedSignal.created_at.desc())
        .limit(WINDOW)
    ).all()

    base_target = LEVEL_TARGET.get(profile.level if profile else "beginner", 1)
    if not rows:
        pulse = db.get(UserPulse, user.id)
        if pulse is None:
            pulse = UserPulse(user_id=user.id)
            db.add(pulse)
        pulse.focus_topic = ""
        pulse.pace = "balanced"
        pulse.difficulty_target = base_target
        pulse.signal_count = 0
        pulse.skip_count = 0
        pulse.deep_count = 0
        pulse.exploration = False
        pulse.summary = _empty_pulse(profile)["summary"]
        pulse.interests = {}
        pulse.type_affinity = {}
        pulse.confidence = "low"
        return pulse

    interests: dict[str, float] = {}
    type_affinity: dict[str, float] = {}
    visible_times: list[int] = []
    high_samples = 0
    high_skip = 0
    high_deep = 0
    skip_count = 0
    deep_count = 0
    last_deep: tuple[FeedSignal, Post] | None = None

    for index, (signal, post) in enumerate(rows):
        weight = ACTION_WEIGHTS.get(signal.action, 0.0) * (0.92 ** index)
        interests[post.topic] = interests.get(post.topic, 0.0) + weight
        type_affinity[post.type] = type_affinity.get(post.type, 0.0) + weight
        if signal.action != "tap":
            visible_times.append(signal.visible_ms)
        if signal.action in {"skip", "quick_skip"}:
            skip_count += 1
        if signal.action == "deep":
            deep_count += 1
            if last_deep is None:
                last_deep = (signal, post)
        if post.difficulty >= 3 and signal.action != "tap":
            high_samples += 1
            if signal.action in {"skip", "quick_skip"}:
                high_skip += 1
            if signal.action == "deep":
                high_deep += 1

    max_abs = max((abs(value) for value in interests.values()), default=0.0)
    if max_abs > 0:
        interests = {key: round(value / max_abs, 3) for key, value in interests.items()}
    max_type = max((abs(value) for value in type_affinity.values()), default=0.0)
    if max_type > 0:
        type_affinity = {key: round(value / max_type, 3) for key, value in type_affinity.items()}

    focus_topic = ""
    positive = {key: value for key, value in interests.items() if value > 0}
    if positive:
        focus_topic = max(positive, key=positive.get)

    pace = "balanced"
    median_ms = 0.0
    if visible_times:
        median_ms = float(median(visible_times))
        if median_ms < FAST_PACE_MS:
            pace = "fast"
        elif median_ms >= DEEP_PACE_MS:
            pace = "deep"

    target = base_target
    if high_samples >= 3 and high_skip / high_samples > 0.6:
        target -= 1
    elif high_samples >= 3 and high_deep / high_samples > 0.5:
        target += 1
    target = max(1, min(4, target))

    recent_topics = [post.topic for _, post in rows[:20]]
    top_share = (
        max(recent_topics.count(topic) for topic in set(recent_topics)) / len(recent_topics)
        if recent_topics
        else 0.0
    )
    exploration = len(recent_topics) >= 5 and top_share > 0.6

    signal_count = len(rows)
    confidence = "low" if signal_count < CONFIDENCE_LOW else "medium" if signal_count < CONFIDENCE_MEDIUM else "high"

    if signal_count < CONFIDENCE_LOW:
        summary = "样本还太少。再刷几篇，我才能看出你真正愿意停下来的主题；停留不等于掌握。"
    else:
        parts: list[str] = []
        if focus_topic:
            parts.append(f"你在「{focus_topic}」停留更久")
        if pace == "fast":
            parts.append(f"中位停留 {median_ms / 1000:.0f} 秒，刷得偏快")
        elif pace == "deep":
            parts.append(f"中位停留 {median_ms / 1000:.0f} 秒，看得比较深")
        if target < base_target:
            parts.append("高难度内容被快速划走，下一批先降难度")
        elif target > base_target:
            parts.append("高难度内容你反而停得久，下一批加一点挑战")
        if exploration:
            parts.append("单一主题占比偏高，下一批换一个领域")
        if last_deep is not None:
            parts.append(
                f"最近在「{last_deep[1].title[:18]}」停了 {last_deep[0].visible_ms / 1000:.0f} 秒"
            )
        summary = "；".join(parts[:4]) + "。"
    summary = summary[:220]

    pulse = db.get(UserPulse, user.id)
    if pulse is None:
        pulse = UserPulse(user_id=user.id)
        db.add(pulse)
    pulse.focus_topic = focus_topic
    pulse.pace = pace
    pulse.difficulty_target = target
    pulse.signal_count = signal_count
    pulse.skip_count = skip_count
    pulse.deep_count = deep_count
    pulse.exploration = exploration
    pulse.summary = summary
    pulse.interests = interests
    pulse.type_affinity = type_affinity
    pulse.confidence = confidence
    return pulse
