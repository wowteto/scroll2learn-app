from __future__ import annotations

import asyncio

from sqlalchemy import select

from app.database import SessionLocal
from app.models import ContentReport, Post, PostSource
from app.services import search


def _first_post(client, headers):
    return client.get("/api/feed?limit=1", headers=headers).json()["items"][0]


def _import_book(client, auth):
    text = "# 第一章\n\n" + "这一章讲一个最小知识点。" * 12 + "\n\n# 第二章\n\n" + "这一章再讲一个例子。" * 12
    response = client.post(
        "/api/materials/import",
        headers=auth["headers"],
        files={"file": ("book.md", text.encode(), "text/markdown")},
        data={"title": "来源核验样书"},
    )
    assert response.status_code == 200
    return response.json()


def test_empty_material_source_is_unverified_without_network(client, auth):
    imported = _import_book(client, auth)
    feed = client.get("/api/feed?limit=10", headers=auth["headers"]).json()
    post = next(item for item in feed["items"] if item["topic"] == imported["topic"])
    admin = {"X-Admin-Token": "test-admin-token"}
    response = client.post("/api/admin/sources/verify", headers=admin, json={"post_id": post["id"]})
    assert response.status_code == 200
    assert response.json()["checked"] == 1
    assert response.json()["unverified"] == 1

    with SessionLocal() as db:
        source = db.scalar(select(PostSource).where(PostSource.post_id == post["id"]))
    assert source is not None
    assert source.verification_status == "unverified"
    assert source.url == ""


def test_verify_endpoint_requires_admin(client, auth):
    response = client.post("/api/admin/sources/verify", headers=auth["headers"], json={})
    assert response.status_code == 403


def test_search_provider_none_returns_empty(monkeypatch):
    monkeypatch.setattr(search.settings, "search_provider", "none")
    assert asyncio.run(search.search_web("进程 线程")) == []


def test_search_unknown_provider_errors(monkeypatch):
    monkeypatch.setattr(search.settings, "search_provider", "unknown")
    try:
        asyncio.run(search.search_web("进程 线程"))
    except ValueError as exc:
        assert "未知" in str(exc)
    else:
        raise AssertionError("unknown provider must raise")


def test_grounded_url_filter_only_keeps_search_results():
    results = [
        search.SearchResult("A", "https://example.org/a", "snippet", "wikipedia"),
        search.SearchResult("B", "https://example.org/b", "snippet", "wikipedia"),
    ]
    kept = search.filter_grounded_urls(
        ["https://example.org/a", "https://fake.example/a", "https://example.org/b"],
        results,
    )
    assert kept == ["https://example.org/a", "https://example.org/b"]


def test_report_is_private_and_admin_can_resolve(client, auth, second_auth):
    headers = auth["headers"]
    item = _first_post(client, headers)
    for _ in range(3):
        response = client.post(
            f"/api/posts/{item['id']}/report",
            headers=headers,
            json={"reason": "factual_error", "detail": "测试报告"},
        )
        assert response.status_code == 200
    assert response.json()["report_count"] >= 3

    admin_denied = client.get("/api/admin/reports", headers=second_auth["headers"])
    assert admin_denied.status_code == 403

    reports = client.get("/api/admin/reports", headers={"X-Admin-Token": "test-admin-token"}).json()
    assert reports["open"] >= 3
    assert any(report["post_id"] == item["id"] for report in reports["items"])

    with SessionLocal() as db:
        rows = list(db.scalars(select(ContentReport).where(ContentReport.post_id == item["id"])).all())
        post = db.get(Post, item["id"])
    assert rows
    assert all(row.user_id == auth["user"]["id"] for row in rows)
    assert post is not None and post.report_count >= 3

    resolved = client.post(
        f"/api/admin/reports/{reports['items'][0]['id']}/resolve",
        headers={"X-Admin-Token": "test-admin-token"},
    )
    assert resolved.status_code == 200

    feed = client.get("/api/feed?limit=20", headers=headers).json()
    matching = [card for card in feed["items"] if card["id"] == item["id"]]
    if matching:
        assert "报告" in matching[0]["reason"]
