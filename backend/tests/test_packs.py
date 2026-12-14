from __future__ import annotations

import pytest
from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import AIPersona, KnowledgeEdge, KnowledgeNode, Post, PostSource


def _persona_pack(personas=None, **overrides):
    return {
        "format": "shuaxue-pack",
        "version": 1,
        "kind": "persona",
        "name": "测试人格包",
        "author": "tester",
        "license": "CC-BY-4.0",
        "data": {"personas": personas or []},
        **overrides,
    }


def _topic_pack(**overrides):
    return {
        "format": "shuaxue-pack",
        "version": 1,
        "kind": "topic",
        "name": "测试知识包",
        "data": {
            "nodes": [
                {"slug": "pack-node-a", "name": "节点 A", "domain": "测试", "summary": "A 的摘要", "difficulty": 2},
                {"slug": "pack-node-b", "name": "节点 B", "domain": "测试", "summary": "B 的摘要", "difficulty": 3},
            ],
            "edges": [{"from": "pack-node-a", "to": "pack-node-b", "relation": "prerequisite"}],
            "posts": [
                {
                    "title": "包里的第一张卡",
                    "summary": "这是一张来自知识包的卡片",
                    "body": "正文内容",
                    "domain": "测试",
                    "topic": "测试",
                    "type": "EXPLAIN",
                    "difficulty": 2,
                    "core_points": ["要点一", "要点二"],
                    "node_slugs": ["pack-node-a"],
                    "sources": [{"title": "例子", "url": "https://example.com/a", "publisher": "example"}],
                }
            ],
        },
        **overrides,
    }


def test_pack_home_reports_format_and_stats(client):
    body = client.get("/api/packs").json()
    assert body["format"] == "shuaxue-pack"
    assert body["version"] == 1
    assert {"persona", "topic"} <= set(body["kinds"])
    assert body["stats"]["personas"] >= 5


def test_catalog_lists_official_packs(client):
    items = client.get("/api/packs/catalog").json()["items"]
    assert items, "官方包目录不应为空"
    ids = {item["id"] for item in items}
    assert {"socratic-coach", "probability-101", "computer-basics"} <= ids
    for item in items:
        assert item["kind"] in {"persona", "topic"}
        assert item["license"]


def test_catalog_item_returns_valid_pack(client):
    pack = client.get("/api/packs/catalog/socratic-coach").json()
    assert pack["format"] == "shuaxue-pack"
    # 官方包必须能通过导入校验
    imported = client.post("/api/packs/import", json=pack)
    assert imported.status_code == 200
    assert imported.json()["personas"]["created"] >= 1


def test_catalog_item_unknown_is_404(client):
    assert client.get("/api/packs/catalog/nope-pack").status_code == 404
    assert client.get("/api/packs/catalog/..%2Fetc%2Fpasswd").status_code == 404


def test_official_topic_pack_imports_into_feed(client):
    pack = client.get("/api/packs/catalog/probability-101").json()
    result = client.post("/api/packs/import", json=pack).json()
    assert result["nodes"]["created"] >= 3
    assert result["posts"]["created"] >= 1


def test_export_persona_pack_contains_no_secrets(client):
    pack = client.get("/api/packs/export?kind=persona").json()
    assert pack["format"] == "shuaxue-pack"
    assert pack["kind"] == "persona"
    assert pack["data"]["personas"]
    text = str(pack).lower()
    for forbidden in ("api_key", "apikey", "bearer", "local_config", "sk-", "gsk_"):
        assert forbidden not in text


def test_import_persona_pack_creates_and_dedupes(client):
    pack = _persona_pack(
        [
            {"key": "pack-teacher", "name": "包老师", "emoji": "📦", "style": "teacher", "system_prompt": "你是包老师，只讲例子。"},
            {"key": "pack-skeptic", "name": "包怀疑", "emoji": "🤨", "style": "skeptic", "system_prompt": "你是包怀疑，先质疑前提。"},
        ]
    )
    first = client.post("/api/packs/import", json=pack)
    assert first.status_code == 200
    body = first.json()
    assert body["personas"]["created"] == 2

    with SessionLocal() as db:
        keys = set(db.scalars(select(AIPersona.key)).all())
    assert {"pack-teacher", "pack-skeptic"} <= keys

    second = client.post("/api/packs/import", json=pack)
    assert second.status_code == 200
    assert second.json()["personas"]["created"] == 0
    assert second.json()["personas"]["skipped"] == 2


def test_import_persona_overwrite_updates_prompt(client):
    pack = _persona_pack(
        [{"key": "pack-over", "name": "旧名", "emoji": "🙂", "style": "teacher", "system_prompt": "旧 prompt"}]
    )
    client.post("/api/packs/import", json=pack)
    pack2 = _persona_pack(
        [{"key": "pack-over", "name": "新名", "emoji": "🙂", "style": "teacher", "system_prompt": "新 prompt"}]
    )
    result = client.post("/api/packs/import?overwrite=true", json=pack2).json()
    assert result["personas"]["updated"] == 1
    with SessionLocal() as db:
        persona = db.scalar(select(AIPersona).where(AIPersona.key == "pack-over"))
        assert persona.name == "新名"
        assert persona.system_prompt == "新 prompt"


def test_import_topic_pack_creates_nodes_edges_posts(client):
    response = client.post("/api/packs/import", json=_topic_pack())
    assert response.status_code == 200
    body = response.json()
    assert body["nodes"]["created"] == 2
    assert body["edges"]["created"] == 1
    assert body["posts"]["created"] == 1

    with SessionLocal() as db:
        slugs = set(db.scalars(select(KnowledgeNode.slug)).all())
        assert {"pack-node-a", "pack-node-b"} <= slugs
        assert db.scalar(select(func.count()).select_from(KnowledgeEdge)) >= 1
        post = db.scalar(select(Post).where(Post.title == "包里的第一张卡"))
        assert post is not None
        assert post.provider.startswith("pack:")
        assert post.status == "published"
        assert db.scalar(select(func.count()).select_from(PostSource).where(PostSource.post_id == post.id)) == 1


def test_import_topic_pack_is_idempotent(client):
    client.post("/api/packs/import", json=_topic_pack())
    second = client.post("/api/packs/import", json=_topic_pack()).json()
    assert second["nodes"]["created"] == 0
    assert second["nodes"]["updated"] == 2
    assert second["posts"]["created"] == 0
    assert second["posts"]["skipped"] == 1
    with SessionLocal() as db:
        count = db.scalar(select(func.count()).select_from(Post).where(Post.title == "包里的第一张卡"))
    assert count == 1


@pytest.mark.parametrize(
    "payload,message",
    [
        ({"format": "other", "version": 1, "kind": "persona", "data": {}}, "不是刷学包"),
        ({"format": "shuaxue-pack", "version": 2, "kind": "persona", "data": {}}, "version"),
        ({"format": "shuaxue-pack", "version": 1, "kind": "video", "data": {}}, "kind"),
        ({"format": "shuaxue-pack", "version": 1, "kind": "persona"}, "data"),
    ],
)
def test_rejects_malformed_packs(client, payload, message):
    response = client.post("/api/packs/import", json=payload)
    assert response.status_code == 400
    assert message in response.json()["detail"]


def test_rejects_bad_persona_fields(client):
    bad_key = _persona_pack([{"key": "Bad Key!", "name": "x", "system_prompt": "p"}])
    assert client.post("/api/packs/import", json=bad_key).status_code == 400

    too_long = _persona_pack([{"key": "okkey", "name": "x", "system_prompt": "p" * 5000}])
    assert client.post("/api/packs/import", json=too_long).status_code == 400


def test_rejects_empty_persona_pack(client):
    response = client.post("/api/packs/import", json=_persona_pack([]))
    assert response.status_code == 400
    assert "不能为空" in response.json()["detail"]


def test_export_topic_pack_excludes_private_posts(client):
    client.post("/api/packs/import", json=_topic_pack())
    # 造一张私有卡（教材衍生），不应出现在导出里
    with SessionLocal() as db:
        from app.models import User, new_id

        user = User(handle="private-export", account_type="anonymous", is_anonymous=True)
        db.add(user)
        db.flush()
        persona = db.scalar(select(AIPersona))
        db.add(
            Post(
                id=new_id(),
                author_persona_id=persona.id,
                user_id=user.id,
                visibility="private",
                type="EXPLAIN",
                title="私人卡不该导出",
                body="b",
                summary="s",
                cover={},
                topic="私",
                domain="私",
                difficulty=1,
                learn_goal="g",
                core_points=["c"],
                prerequisites=[],
                discussion_question="q",
                ai_generated=True,
                provider="seed",
                model="curated",
                status="published",
            )
        )
        db.commit()

    pack = client.get("/api/packs/export?kind=topic&limit=100").json()
    titles = [post["title"] for post in pack["data"]["posts"]]
    assert "私人卡不该导出" not in titles


def test_remote_import_requires_admin_token(client, monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "allow_remote_setup", False)
    from types import SimpleNamespace

    from fastapi import HTTPException

    from app.deps import require_local_owner

    with pytest.raises(HTTPException):
        require_local_owner(SimpleNamespace(client=SimpleNamespace(host="203.0.113.5")), None)


def test_pack_import_post_without_sources_is_fine(client):
    pack = _topic_pack()
    pack["data"]["posts"][0]["sources"] = []
    assert client.post("/api/packs/import", json=pack).status_code == 200
