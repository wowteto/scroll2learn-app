from __future__ import annotations

from sqlalchemy import select

from app.database import SessionLocal
from app.models import PersonaMemory, PersonaRelationship


def _first_post(client, headers):
    return client.get("/api/feed?limit=1", headers=headers).json()["items"][0]


def test_author_always_replies_and_memory_is_saved(client, auth):
    headers = auth["headers"]
    item = _first_post(client, headers)
    detail = client.get(f"/api/posts/{item['id']}", headers=headers).json()
    author_key = detail["author"]["key"]

    response = client.post(
        f"/api/posts/{item['id']}/comments",
        headers=headers,
        json={"body": "这篇的结论在什么条件下会失效？@阿疑 你怎么看？"},
    )
    assert response.status_code == 200
    replies = response.json()["ai_replies"]
    assert 2 <= len(replies) <= 4
    keys = {reply["persona"]["key"] for reply in replies}
    assert author_key in keys, "post author must participate"
    assert "skeptic" in keys, "mentioned persona must reply"

    bodies = [reply["body"] for reply in replies]
    assert any("先回应" in body for body in bodies), "AI replies should address each other"

    with SessionLocal() as db:
        memories = list(
            db.scalars(select(PersonaMemory).where(PersonaMemory.user_id == auth["user"]["id"])).all()
        )
        relationships = list(
            db.scalars(select(PersonaRelationship).where(PersonaRelationship.user_id == auth["user"]["id"])).all()
        )
    assert memories
    assert any(memory.interaction_count >= 1 for memory in memories)
    assert relationships
    assert all(relation.interactions >= 1 for relation in relationships)

    personas = client.get("/api/personas", headers=headers).json()
    memories_payload = [p["memory"] for p in personas["personas"] if p["memory"]]
    assert memories_payload
    assert any(memory["interaction_count"] >= 1 for memory in memories_payload)
    assert personas["relationships"]


def test_memory_count_grows_across_comments(client, auth):
    headers = auth["headers"]
    item = _first_post(client, headers)
    author_id = client.get(f"/api/posts/{item['id']}", headers=headers).json()["author"]["id"]

    for text in ["第一次聊：这里最容易误解什么？", "第二次聊：能给一个反例吗？"]:
        response = client.post(f"/api/posts/{item['id']}/comments", headers=headers, json={"body": text})
        assert response.status_code == 200

    with SessionLocal() as db:
        memory = db.scalar(
            select(PersonaMemory).where(
                PersonaMemory.user_id == auth["user"]["id"],
                PersonaMemory.persona_id == author_id,
            )
        )
    assert memory is not None
    assert memory.interaction_count >= 2
    assert memory.topics


def test_ai_dialogue_creates_thread_and_relationship(client, auth):
    headers = auth["headers"]
    item = _first_post(client, headers)
    response = client.post(f"/api/posts/{item['id']}/ai-dialogue", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["comment"]["is_ai"] is True
    assert len(body["comment"]["replies"]) == 1
    assert body["comment"]["replies"][0]["is_ai"] is True
    assert body["comment"]["persona"]["key"] != body["comment"]["replies"][0]["persona"]["key"]

    with SessionLocal() as db:
        relationships = list(
            db.scalars(select(PersonaRelationship).where(PersonaRelationship.user_id == auth["user"]["id"])).all()
        )
    assert relationships
    assert relationships[0].interactions >= 1


def test_persona_memory_isolated_between_users(client, auth, second_auth):
    headers = auth["headers"]
    item = _first_post(client, headers)
    client.post(f"/api/posts/{item['id']}/comments", headers=headers, json={"body": "用户 A 的私人讨论"})

    other_personas = client.get("/api/personas", headers=second_auth["headers"]).json()
    assert all(persona["memory"] is None for persona in other_personas["personas"])
    assert other_personas["relationships"] == []

    with SessionLocal() as db:
        other_memories = list(
            db.scalars(
                select(PersonaMemory).where(PersonaMemory.user_id == second_auth["user"]["id"])
            ).all()
        )
    assert other_memories == []
