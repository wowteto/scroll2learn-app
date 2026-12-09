from __future__ import annotations

from sqlalchemy import select

from app.database import SessionLocal
from app.models import FeedSignal, Post, UserPulse
from app.services.pulse import classify_action


def _posts(topic: str | None = None, min_difficulty: int | None = None, limit: int = 8) -> list[Post]:
    with SessionLocal() as db:
        stmt = select(Post).where(Post.status == "published")
        if topic:
            stmt = stmt.where(Post.topic == topic)
        if min_difficulty is not None:
            stmt = stmt.where(Post.difficulty >= min_difficulty)
        stmt = stmt.order_by(Post.difficulty, Post.id).limit(limit)
        return list(db.scalars(stmt).all())


def _signals(items) -> dict:
    return {"session_id": "test-session", "items": items}


def test_classification_thresholds():
    assert classify_action(25000, 0.8, False, 0) == "deep"
    assert classify_action(8000, 0.7, False, 0) == "skim"
    assert classify_action(1000, 0.1, False, 0) == "quick_skip"
    assert classify_action(1000, 0.8, False, 500) == "quick_skip"
    assert classify_action(1000, 0.8, False, 0) == "skip"
    assert classify_action(1000, 0.9, True, 900) == "tap"


def test_feed_has_key_point_and_empty_pulse(client, auth):
    feed = client.get("/api/feed?limit=3", headers=auth["headers"]).json()
    assert feed["items"]
    assert all(item["key_point"] for item in feed["items"])
    assert feed["pulse"]["signal_count"] == 0
    assert "停留只算兴趣" in feed["pulse"]["mastery_note"]

    pulse_endpoint = client.get("/api/feed/pulse", headers=auth["headers"]).json()
    assert pulse_endpoint["pulse"]["signal_count"] == 0


def test_signal_batch_classifies_without_touching_mastery(client, auth):
    posts = _posts(limit=4)
    items = [
        {"post_id": posts[0].id, "visible_ms": 25000, "max_ratio": 0.8, "opened": False, "position": 0},
        {"post_id": posts[1].id, "visible_ms": 8000, "max_ratio": 0.7, "opened": False, "position": 1},
        {"post_id": posts[2].id, "visible_ms": 1000, "max_ratio": 0.1, "opened": False, "position": 2, "scroll_speed": 900},
        {"post_id": posts[3].id, "visible_ms": 1200, "max_ratio": 0.9, "opened": True, "position": 3},
    ]
    response = client.post("/api/feed/signals", headers=auth["headers"], json=_signals(items))
    assert response.status_code == 200
    body = response.json()
    assert body["recorded"] == 4
    assert body["ignored"] == 0
    assert body["pulse"]["signal_count"] == 4
    assert body["pulse"]["deep_count"] >= 1
    assert body["pulse"]["skip_count"] >= 1

    with SessionLocal() as db:
        rows = list(
            db.scalars(
                select(FeedSignal).where(FeedSignal.user_id == auth["user"]["id"]).order_by(FeedSignal.created_at)
            ).all()
        )
        actions = {row.post_id: row.action for row in rows}
    assert actions[posts[0].id] == "deep"
    assert actions[posts[1].id] == "skim"
    assert actions[posts[2].id] == "quick_skip"
    assert actions[posts[3].id] == "tap"

    dashboard = client.get("/api/learning/dashboard", headers=auth["headers"]).json()
    assert dashboard["mastery"] == []
    assert dashboard["stats"]["active_nodes"] == 0


def test_invalid_signals_are_ignored_not_fatal(client, auth):
    valid = _posts(limit=1)[0]
    items = [
        {"post_id": valid.id, "visible_ms": 6000, "max_ratio": 0.6},
        {"post_id": "00000000-0000-0000-0000-000000000000", "visible_ms": 6000, "max_ratio": 0.6},
        {"post_id": valid.id, "visible_ms": -100, "max_ratio": 0.6},
        {"post_id": valid.id, "visible_ms": 6000, "max_ratio": 1.5},
    ]
    response = client.post("/api/feed/signals", headers=auth["headers"], json=_signals(items))
    assert response.status_code == 200
    assert response.json()["recorded"] == 1
    assert response.json()["ignored"] == 3

    with SessionLocal() as db:
        count = len(
            list(db.scalars(select(FeedSignal).where(FeedSignal.user_id == auth["user"]["id"])).all())
        )
    assert count == 1


def test_focus_topic_exploration_and_reasons(client, auth):
    psychology = _posts(topic="心理学", limit=4)
    assert len(psychology) >= 3
    items = [
        {"post_id": psychology[index % len(psychology)].id, "visible_ms": 24000, "max_ratio": 0.85, "position": index}
        for index in range(6)
    ]
    response = client.post("/api/feed/signals", headers=auth["headers"], json=_signals(items))
    assert response.status_code == 200
    pulse = response.json()["pulse"]
    assert pulse["focus_topic"] == "心理学"
    assert pulse["exploration"] is True
    assert pulse["deep_count"] == 6
    assert "心理学" in pulse["summary"]

    feed = client.get("/api/feed?limit=12", headers=auth["headers"]).json()
    assert feed["pulse"]["focus_topic"] == "心理学"
    topics = {item["topic"] for item in feed["items"]}
    assert len(topics) >= 2, "exploration should mix other topics"
    reasons = " ".join(item["reason"] for item in feed["items"])
    assert "心理学" in reasons or "换个领域" in reasons or "停留" in reasons

    dashboard = client.get("/api/learning/dashboard", headers=auth["headers"]).json()
    assert dashboard["mastery"] == []


def test_high_difficulty_fast_skips_lower_target(client, auth):
    update = client.patch("/api/auth/me", headers=auth["headers"], json={"level": "advanced"})
    assert update.status_code == 200

    high = _posts(min_difficulty=3, limit=4)
    assert len(high) >= 3
    items = [
        {"post_id": post.id, "visible_ms": 700, "max_ratio": 0.1, "scroll_speed": 900, "position": index}
        for index, post in enumerate(high)
    ]
    response = client.post("/api/feed/signals", headers=auth["headers"], json=_signals(items))
    assert response.status_code == 200
    pulse = response.json()["pulse"]
    assert pulse["difficulty_target"] == 2
    assert pulse["skip_count"] == len(items)
    assert "降难度" in pulse["summary"] or "划走" in pulse["summary"]


def test_high_difficulty_deep_reads_raise_target(client, second_auth):
    update = client.patch("/api/auth/me", headers=second_auth["headers"], json={"level": "intermediate"})
    assert update.status_code == 200

    high = _posts(min_difficulty=3, limit=3)
    items = [
        {"post_id": post.id, "visible_ms": 24000, "max_ratio": 0.9, "position": index}
        for index, post in enumerate(high)
    ]
    response = client.post("/api/feed/signals", headers=second_auth["headers"], json=_signals(items))
    assert response.status_code == 200
    assert response.json()["pulse"]["difficulty_target"] == 3


def test_lower_target_reason_is_not_written_on_harder_posts(client, auth):
    client.patch("/api/auth/me", headers=auth["headers"], json={"level": "advanced"})
    high = _posts(min_difficulty=3, limit=5)
    items = [
        {"post_id": post.id, "visible_ms": 700, "max_ratio": 0.1, "scroll_speed": 900}
        for post in high
    ]
    client.post("/api/feed/signals", headers=auth["headers"], json=_signals(items))
    feed = client.get("/api/feed?limit=12", headers=auth["headers"]).json()
    target = feed["pulse"]["difficulty_target"]
    assert feed["pulse"]["difficulty_base"] == 3
    assert target == 2
    for item in feed["items"]:
        if item["difficulty"] > target:
            assert "先把难度降一点" not in item["reason"]


def test_pulse_and_signals_are_isolated_between_users(client, auth, second_auth):
    posts = _posts(limit=2)
    items = [{"post_id": post.id, "visible_ms": 22000, "max_ratio": 0.8} for post in posts]
    client.post("/api/feed/signals", headers=auth["headers"], json=_signals(items))

    other = client.get("/api/feed/pulse", headers=second_auth["headers"]).json()["pulse"]
    assert other["signal_count"] == 0

    with SessionLocal() as db:
        a_pulse = db.get(UserPulse, auth["user"]["id"])
        b_signals = list(
            db.scalars(select(FeedSignal).where(FeedSignal.user_id == second_auth["user"]["id"])).all()
        )
        b_pulse = db.get(UserPulse, second_auth["user"]["id"])
    assert a_pulse is not None and a_pulse.signal_count >= 1
    assert b_signals == []
    assert b_pulse is None or b_pulse.signal_count == 0
