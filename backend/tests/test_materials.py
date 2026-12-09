from __future__ import annotations

from app.database import SessionLocal
from app.models import LearningMaterial

TEXT = (
    "# 第一章 网络基础\n\n"
    "互联网把数据拆成小包，每个包带着地址和顺序号。TCP 会确认与重传，UDP 不保证可靠但延迟更低。\n\n"
    "这一章的学习目标是理解分组交换和分层。\n\n"
    "# 第二章 进程与线程\n\n"
    "进程拥有独立地址空间，线程共享进程内存。共享数据需要同步，否则会互相踩踏。\n\n"
    "时间片轮转让一个核心看起来能同时运行多个任务。\n"
)


def _import_parts(client, auth, *, filename="notes.md", content=TEXT.encode(), title="我的网络讲义"):
    return client.post(
        "/api/materials/import",
        headers=auth["headers"],
        files={"file": (filename, content, "text/markdown")},
        data={"title": title},
    )


def test_import_material_splits_lessons_and_reads(client, auth):
    response = _import_parts(client, auth)
    assert response.status_code == 200
    body = response.json()
    assert body["lesson_count"] >= 2
    assert body["title"] == "我的网络讲义"
    titles = [lesson["title"] for lesson in body["lessons"]]
    assert any("第一章" in title for title in titles)
    assert any("第二章" in title for title in titles)

    listing = client.get("/api/materials", headers=auth["headers"]).json()["items"]
    assert any(item["id"] == body["id"] for item in listing)

    detail = client.get(f"/api/materials/{body['id']}", headers=auth["headers"]).json()
    assert detail["lessons"][0]["content"]


def test_paste_text_import(client, auth):
    response = client.post(
        "/api/materials/import",
        headers=auth["headers"],
        data={"text": TEXT, "title": "粘贴的讲义"},
    )
    assert response.status_code == 200
    assert response.json()["lesson_count"] >= 2


def test_complete_lesson_updates_progress_without_mastery(client, auth):
    imported = _import_parts(client, auth).json()
    lesson = imported["lessons"][0]
    response = client.post(
        f"/api/materials/{imported['id']}/lessons/{lesson['id']}/complete",
        headers=auth["headers"],
    )
    assert response.status_code == 200
    body = response.json()
    assert body["completed"] is True
    assert body["progress"] > 0

    dashboard = client.get("/api/learning/dashboard", headers=auth["headers"]).json()
    assert dashboard["mastery"] == []
    assert "不直接增加" in body["mastery_note"]


def test_material_is_private_to_user(client, auth, second_auth):
    imported = _import_parts(client, auth).json()
    other_detail = client.get(f"/api/materials/{imported['id']}", headers=second_auth["headers"])
    assert other_detail.status_code == 404
    other_list = client.get("/api/materials", headers=second_auth["headers"]).json()["items"]
    assert other_list == []


def test_rejects_unsupported_and_short_files(client, auth):
    unsupported = _import_parts(client, auth, filename="virus.exe", content=b"hello" * 20)
    assert unsupported.status_code == 400

    short = _import_parts(client, auth, filename="short.txt", content=b"too short")
    assert short.status_code == 400


def test_rejects_oversized_file(client, auth):
    payload = b"a" * (5 * 1024 * 1024 + 1)
    response = _import_parts(client, auth, filename="big.txt", content=payload)
    assert response.status_code == 413


def test_import_creates_private_book_topic_and_cards(client, auth, second_auth):
    imported = _import_parts(client, auth).json()
    assert imported["card_count"] == imported["lesson_count"]
    topic = imported["topic"]
    assert topic

    feed = client.get("/api/feed?limit=20", headers=auth["headers"]).json()
    assert feed["active_topic"] == topic
    assert feed["items"]
    assert all(item["topic"] == topic for item in feed["items"])
    assert all(item["ai"]["generated"] is False for item in feed["items"])
    assert all(item["key_point"] for item in feed["items"])
    assert any(item["topic"] == topic for item in feed["topics"])

    book_post_id = feed["items"][0]["id"]
    owner_detail = client.get(f"/api/posts/{book_post_id}", headers=auth["headers"])
    assert owner_detail.status_code == 200
    other_detail = client.get(f"/api/posts/{book_post_id}", headers=second_auth["headers"])
    assert other_detail.status_code == 404

    other_feed = client.get("/api/feed?limit=20", headers=second_auth["headers"]).json()
    assert all(item["topic"] != topic for item in other_feed["items"])
    other_topics = client.get("/api/topics", headers=second_auth["headers"]).json()["topics"]
    assert all(item["topic"] != topic for item in other_topics)


def test_material_metadata_persists(client, auth):
    _import_parts(client, auth)
    with SessionLocal() as db:
        rows = list(db.query(LearningMaterial).all())
    assert rows
    assert rows[0].user_id == auth["user"]["id"]
    assert all(row.user_id == auth["user"]["id"] for row in rows)
