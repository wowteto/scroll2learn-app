from __future__ import annotations


def first_post_with_quiz(client, headers):
    feed = client.get("/api/feed?limit=10", headers=headers)
    assert feed.status_code == 200
    for item in feed.json()["items"]:
        detail = client.get(f"/api/posts/{item['id']}", headers=headers)
        assert detail.status_code == 200
        for node in detail.json()["knowledge_nodes"]:
            if node.get("quiz"):
                return detail.json(), node
    raise AssertionError("no quiz node found")


def test_health_and_ai_status(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["ai"]["offline"] is True
    assert body["ai"]["provider"] == "offline-engine"

    status = client.get("/api/ai/status")
    assert status.status_code == 200
    assert status.json()["offline"] is True


def test_anonymous_login_requires_token(client):
    assert client.get("/api/feed").status_code == 401
    auth = client.post("/api/auth/anonymous")
    assert auth.status_code == 200
    token = auth.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["profile"]["display_name"].startswith("学习者")


def test_feed_pagination_has_no_duplicates(client, auth):
    headers = auth["headers"]
    cursor = None
    ids: list[str] = []
    pages = 0
    while pages < 10:
        url = "/api/feed?limit=5" + (f"&cursor={cursor}" if cursor else "")
        response = client.get(url, headers=headers)
        assert response.status_code == 200
        payload = response.json()
        page_ids = [item["id"] for item in payload["items"]]
        assert not (set(page_ids) & set(ids)), "duplicate post across pages"
        ids.extend(page_ids)
        cursor = payload["next_cursor"]
        pages += 1
        if not cursor:
            break
    assert len(ids) >= 10
    assert len(ids) == len(set(ids))


def test_feed_refresh_does_not_repeat_recent_batch(client, auth):
    headers = auth["headers"]
    first = client.get("/api/feed?limit=6", headers=headers).json()["items"]
    second = client.get("/api/feed?limit=6", headers=headers).json()["items"]
    assert first and second
    assert not (set(item["id"] for item in first) & set(item["id"] for item in second))


def test_feed_topic_filter_and_search(client, auth):
    headers = auth["headers"]
    filtered = client.get("/api/feed?limit=20&topic=计算机科学", headers=headers)
    assert filtered.status_code == 200
    items = filtered.json()["items"]
    assert items
    assert all(item["topic"] == "计算机科学" for item in items)

    searched = client.get("/api/feed?limit=20&q=CPU", headers=headers)
    assert searched.status_code == 200
    assert any("CPU" in item["title"] for item in searched.json()["items"])


def test_post_detail_is_ai_labelled_with_sources(client, auth):
    headers = auth["headers"]
    item = client.get("/api/feed?limit=1", headers=headers).json()["items"][0]
    detail = client.get(f"/api/posts/{item['id']}", headers=headers)
    assert detail.status_code == 200
    body = detail.json()
    assert body["author"]["is_ai"] is True
    assert body["ai"]["label"] == "AI 博主"
    assert body["sources"]
    assert body["learn_goal"]
    assert body["knowledge_nodes"]
    assert "body" in body


def test_reaction_toggle_updates_real_count_only(client, auth):
    headers = auth["headers"]
    item = client.get("/api/feed?limit=1", headers=headers).json()["items"][0]
    post_id = item["id"]
    first = client.post(f"/api/posts/{post_id}/reactions", headers=headers, json={"kind": "like"})
    assert first.status_code == 200
    assert first.json()["active"] is True
    assert first.json()["counts"]["likes_real"] == 1
    assert first.json()["counts"]["likes_ai"] >= 0

    second = client.post(f"/api/posts/{post_id}/reactions", headers=headers, json={"kind": "like"})
    assert second.status_code == 200
    assert second.json()["active"] is False
    assert second.json()["counts"]["likes_real"] == 0


def test_comment_triggers_distinct_ai_personas_and_notification(client, auth):
    headers = auth["headers"]
    item = client.get("/api/feed?limit=1", headers=headers).json()["items"][0]
    post_id = item["id"]
    response = client.post(
        f"/api/posts/{post_id}/comments",
        headers=headers,
        json={"body": "我想知道这个概念的反例，@阿疑 你怎么看？"},
    )
    assert response.status_code == 200
    payload = response.json()
    replies = payload["ai_replies"]
    assert 2 <= len(replies) <= 4
    keys = {reply["persona"]["key"] for reply in replies}
    assert "skeptic" in keys, "mentioned persona must reply"
    assert len({reply["body"] for reply in replies}) == len(replies)
    assert all(reply["is_ai"] is True for reply in replies)
    assert payload["comment"]["is_ai"] is False

    tree = client.get(f"/api/posts/{post_id}/comments", headers=headers).json()
    written = next(root for root in tree["comments"] if root["body"].startswith("我想知道"))
    assert len(written["replies"]) >= 2

    notes = client.get("/api/notifications", headers=headers).json()
    assert notes["unread"] >= 1
    assert any(note["type"] == "ai_reply" for note in notes["items"])


def test_nested_reply_depth(client, auth):
    headers = auth["headers"]
    item = client.get("/api/feed?limit=1", headers=headers).json()["items"][0]
    post_id = item["id"]
    created = client.post(
        f"/api/posts/{post_id}/comments", headers=headers, json={"body": "第一层评论"}
    ).json()
    ai_comment_id = created["ai_replies"][0]["id"]
    nested = client.post(
        f"/api/posts/{post_id}/comments",
        headers=headers,
        json={"body": "追问：那这个条件具体是什么？", "parent_id": ai_comment_id},
    )
    assert nested.status_code == 200
    assert nested.json()["comment"]["depth"] == 2
    assert nested.json()["ai_replies"]


def test_quiz_updates_mastery_and_wrong_answer_does_not_add(client, auth):
    headers = auth["headers"]
    detail, node = first_post_with_quiz(client, headers)
    correct = client.post(
        "/api/learning/quiz",
        headers=headers,
        json={"node_id": node["id"], "answers": [node["quiz"]["answer"]], "post_id": detail["id"]},
    )
    assert correct.status_code == 200
    body = correct.json()
    assert body["correct"] is True
    assert body["mastery"]["score"] == 8

    wrong_choice = 0 if node["quiz"]["answer"] != 0 else 1
    wrong = client.post(
        "/api/learning/quiz",
        headers=headers,
        json={"node_id": node["id"], "answers": [wrong_choice], "post_id": detail["id"]},
    )
    assert wrong.status_code == 200
    assert wrong.json()["correct"] is False
    assert wrong.json()["mastery"]["score"] <= 8


def test_goal_parse_and_unknown_domain(client, auth):
    headers = auth["headers"]
    known = client.post("/api/learning/goal", headers=headers, json={"goal": "我想学习计算机科学"})
    assert known.status_code == 200
    body = known.json()
    assert body["covered"] is True
    assert body["domain"] == "计算机科学"
    assert len(body["nodes"]) >= 3
    assert body["posts"]

    unknown = client.post("/api/learning/goal", headers=headers, json={"goal": "我想学习园艺设计"})
    assert unknown.status_code == 200
    assert unknown.json()["covered"] is False
    assert "计算机科学" in unknown.json()["suggestions"]


def test_explanation_updates_understanding_evidence(client, auth):
    headers = auth["headers"]
    detail, node = first_post_with_quiz(client, headers)
    response = client.post(
        "/api/learning/explain",
        headers=headers,
        json={
            "node_id": node["id"],
            "text": "进程是一个正在运行的程序，有独立地址空间；线程共享同一进程的内存，所以线程通信便宜但需要同步。",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert 0 <= body["evaluation"]["score"] <= 100
    assert body["mastery"]["evidence_level"] in {"understanding", "mastery"}
    assert body["ai"]["offline"] is True


def test_private_data_is_isolated_between_users(client, auth, second_auth):
    detail, node = first_post_with_quiz(client, auth["headers"])
    client.post(
        "/api/learning/quiz",
        headers=auth["headers"],
        json={"node_id": node["id"], "answers": [node["quiz"]["answer"]], "post_id": detail["id"]},
    )
    client.post(
        f"/api/posts/{detail['id']}/comments",
        headers=auth["headers"],
        json={"body": "我的私人学习评论"},
    )

    dashboard = client.get("/api/learning/dashboard", headers=second_auth["headers"])
    assert dashboard.status_code == 200
    assert dashboard.json()["stats"]["active_nodes"] == 0
    assert dashboard.json()["mastery"] == []

    notes = client.get("/api/notifications", headers=second_auth["headers"])
    assert notes.status_code == 200
    assert notes.json()["items"] == []

    admin_denied = client.get("/api/admin/stats", headers=second_auth["headers"])
    assert admin_denied.status_code == 403


def test_ai_provider_failure_falls_back_to_offline(client, auth, monkeypatch):
    from app.services import ai

    monkeypatch.setattr(ai.settings, "ai_provider", "custom")
    monkeypatch.setattr(ai.settings, "ai_base_url", "http://127.0.0.1:9/v1")
    monkeypatch.setattr(ai.settings, "ai_api_key", "test-key")
    monkeypatch.setattr(ai.settings, "ai_model", "test-model")
    monkeypatch.setattr(ai.settings, "ai_max_retries", 0)
    monkeypatch.setattr(ai.settings, "ai_timeout_seconds", 0.2)

    item = client.get("/api/feed?limit=1", headers=auth["headers"]).json()["items"][0]
    response = client.post(
        f"/api/posts/{item['id']}/comments",
        headers=auth["headers"],
        json={"body": "测试失败降级是否仍然能回复"},
    )
    assert response.status_code == 200
    assert 2 <= len(response.json()["ai_replies"]) <= 4
    assert response.json()["ai_mode"] == "offline-engine"

    logs = client.get("/api/admin/logs", headers={"X-Admin-Token": "test-admin-token"}).json()["items"]
    assert any(log["success"] is False for log in logs), "failed provider attempt must be logged"


def test_admin_prompt_update_creates_new_version(client, auth):
    created = client.put(
        "/api/admin/prompts/comment_reply",
        headers={"X-Admin-Token": "test-admin-token"},
        json={
            "version": "1.0.1-test",
            "body": "你是刷学的讨论引擎。必须输出 JSON，且不得虚构来源。" * 2,
            "enabled": True,
        },
    )
    assert created.status_code == 200
    prompts = client.get("/api/admin/prompts", headers={"X-Admin-Token": "test-admin-token"}).json()
    versions = {item["version"] for item in prompts["items"] if item["key"] == "comment_reply"}
    assert "1.0.1-test" in versions


def test_feed_timestamps_include_utc_offset(client, auth):
    item = client.get("/api/feed?limit=1", headers=auth["headers"]).json()["items"][0]
    assert item["published_at"]
    assert item["published_at"].endswith("+00:00") or item["published_at"].endswith("Z")


def test_admin_requires_token_and_reports_real_counts(client, auth):
    denied = client.get("/api/admin/stats")
    assert denied.status_code == 403

    stats = client.get(
        "/api/admin/stats", headers={"X-Admin-Token": "test-admin-token"}
    )
    assert stats.status_code == 200
    body = stats.json()
    assert body["counts"]["posts"] == 24
    assert body["counts"]["users"] >= 1
    assert "by_task" in body["ai"]

    prompts = client.get("/api/admin/prompts", headers={"X-Admin-Token": "test-admin-token"})
    assert prompts.status_code == 200
    keys = {item["key"] for item in prompts.json()["items"]}
    assert {"post_generate", "comment_reply", "discussion_summary", "goal_parse", "explain_eval"} <= keys


def test_public_user_cannot_hit_admin_even_with_bearer(client, auth):
    response = client.get("/api/admin/logs", headers=auth["headers"])
    assert response.status_code == 403


def test_dashboard_graph_and_collections(client, auth):
    headers = auth["headers"]
    item = client.get("/api/feed?limit=1", headers=headers).json()["items"][0]
    client.post(f"/api/posts/{item['id']}/reactions", headers=headers, json={"kind": "collect"})
    dashboard = client.get("/api/learning/dashboard", headers=headers)
    assert dashboard.status_code == 200
    body = dashboard.json()
    assert body["graph"]["nodes"]
    assert body["graph"]["edges"]
    assert any(card["id"] == item["id"] for card in body["collections"])
