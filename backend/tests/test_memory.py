from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.models import MemoryEvent, UserModel
from app.services import memory


@pytest.fixture(autouse=True)
def _force_hash_mode(monkeypatch):
    """Memory tests must not depend on a local embedding model being configured."""
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "ai_embedding_model", "")
    monkeypatch.setattr(get_settings(), "ai_embedding_base_url", "")


def _add_event(db, user_id, summary, kind="chat", days=0, weight=1.0):
    event = memory.record_event(db, user_id, kind, summary, weight=weight, detail={"topic": "概率"})
    event.created_at = datetime.now(timezone.utc) - timedelta(days=days)
    db.flush()
    return event


def test_embedding_is_deterministic_and_normalized():
    a = memory.embed_text("概率 直觉 例子")
    b = memory.embed_text("概率 直觉 例子")
    assert a == b
    assert len(a) == memory.EMBED_DIM
    assert abs(sum(v * v for v in a) - 1.0) < 0.01


def test_cosine_prefers_related_text():
    query = memory.embed_text("概率 直觉")
    near = memory.embed_text("概率 直觉 例子")
    far = memory.embed_text("免疫 细胞 基因")
    assert memory.cosine(query, near) > memory.cosine(query, far)


def test_record_and_retrieve_orders_by_relevance(client):
    from app.database import SessionLocal

    with SessionLocal() as db:
        user = client.post("/api/auth/anonymous").json()["user"]
        uid = user["id"]
        _add_event(db, uid, "用户喜欢用生活例子解释概率")
        _add_event(db, uid, "用户问过免疫细胞怎么工作")
        db.commit()
        hits = memory.retrieve(db, uid, "概率 例子", limit=2)
    assert hits
    assert "概率" in hits[0]["summary"]


def test_retrieval_respects_recency_when_text_equal():
    from app.database import SessionLocal

    with SessionLocal() as db:
        user_id = "u-recency"
        # 直接插库，不依赖 API 用户（外键在 SQLite 未强制时仍可用）
        from app.models import User, new_id

        db.add(User(id=user_id, handle="recency-test", account_type="anonymous", is_anonymous=True))
        db.flush()
        old = _add_event(db, user_id, "同样的记忆内容", days=90)
        new = _add_event(db, user_id, "同样的记忆内容", days=1)
        db.commit()
        hits = memory.retrieve(db, user_id, "同样的记忆内容", limit=2)
    assert hits[0]["id"] == new.id
    assert hits[1]["id"] == old.id


def test_consolidate_builds_traits_and_summary(client):
    from app.database import SessionLocal

    with SessionLocal() as db:
        user_id = client.post("/api/auth/anonymous").json()["user"]["id"]
        _add_event(db, user_id, "用户喜欢类比和例子")
        _add_event(db, user_id, "用户准备考试，想刷题")
        db.commit()
        model = memory.consolidate(db, user_id)
        db.commit()
    assert model.event_count == 2
    assert "类比" in model.traits["preferred"]
    assert model.summary


def test_consolidate_decays_and_prunes_old_light_events(client):
    from app.database import SessionLocal

    with SessionLocal() as db:
        user_id = client.post("/api/auth/anonymous").json()["user"]["id"]
        old = _add_event(db, user_id, "很久以前很轻的记忆", days=200, weight=0.05)
        _add_event(db, user_id, "最近的记忆", days=1)
        db.commit()
        memory.consolidate(db, user_id)
        db.commit()
        remaining = db.get(MemoryEvent, old.id)
    assert remaining is None


def test_memory_api_lists_and_masks_nothing_private(client):
    from app.database import SessionLocal

    with SessionLocal() as db:
        user_id = client.post("/api/auth/anonymous").json()["user"]["id"]
        _add_event(db, user_id, "用户问过概率的期望")
        db.commit()

    token = client.post("/api/auth/anonymous").json()["access_token"]
    # 另一个用户看不到这条记忆
    other = {"Authorization": f"Bearer {token}"}
    me = client.get("/api/memory", headers=other).json()
    assert me["events"] == []


def test_memory_endpoint_and_delete(client):
    from app.database import SessionLocal

    anon_headers = {"Authorization": f"Bearer {client.post('/api/auth/anonymous').json()['access_token']}"}
    with SessionLocal() as db:
        user_id = client.get("/api/auth/me", headers=anon_headers).json()["id"]
        event = _add_event(db, user_id, "用户说喜欢视频讲解")
        db.commit()
        event_id = event.id

    listing = client.get("/api/memory", headers=anon_headers).json()
    assert any(item["id"] == event_id for item in listing["events"])

    deleted = client.delete(f"/api/memory/{event_id}", headers=anon_headers)
    assert deleted.status_code == 200
    assert client.get("/api/memory", headers=anon_headers).json()["events"] == []

    missing = client.delete("/api/memory/does-not-exist", headers=anon_headers)
    assert missing.status_code == 404


def test_forget_everything(client):
    from app.database import SessionLocal

    headers = {"Authorization": f"Bearer {client.post('/api/auth/anonymous').json()['access_token']}"}
    with SessionLocal() as db:
        user_id = client.get("/api/auth/me", headers=headers).json()["id"]
        _add_event(db, user_id, "记忆一")
        _add_event(db, user_id, "记忆二")
        db.commit()

    response = client.post("/api/memory/forget", headers=headers)
    assert response.status_code == 200
    assert response.json()["removed"] == 2
    assert client.get("/api/memory", headers=headers).json()["events"] == []


def test_memory_requires_login(client):
    assert client.get("/api/memory").status_code == 401


def test_context_text_includes_retrieved_memory(client):
    from app.database import SessionLocal

    with SessionLocal() as db:
        user_id = client.post("/api/auth/anonymous").json()["user"]["id"]
        _add_event(db, user_id, "用户喜欢用生活例子解释概率里的期望")
        db.commit()
        text = memory.context_text(db, user_id, "概率 例子")
    assert "之前聊过" in text
    assert "期望" in text


def test_retrieve_can_filter_by_persona(client):
    from app.database import SessionLocal
    from app.models import AIPersona
    from sqlalchemy import select

    with SessionLocal() as db:
        user_id = client.post("/api/auth/anonymous").json()["user"]["id"]
        persona = db.scalar(select(AIPersona))
        memory.record_event(db, user_id, "chat", "和这个人格的记忆", persona_id=persona.id)
        memory.record_event(db, user_id, "chat", "和别的人格无关记忆", persona_id=None)
        db.commit()
        hits = memory.retrieve(db, user_id, "记忆", persona_id=persona.id)
    assert hits
    assert all("无关" not in item["summary"] for item in hits)
