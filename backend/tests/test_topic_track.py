from __future__ import annotations


def _set_active(client, headers, topic):
    return client.put("/api/auth/preferences", headers=headers, json={"active_topic": topic})


def test_active_topic_persists_and_filters_feed(client, auth):
    headers = auth["headers"]
    response = _set_active(client, headers, "计算机科学")
    assert response.status_code == 200
    assert response.json()["preferences"]["active_topic"] == "计算机科学"

    feed = client.get("/api/feed?limit=20", headers=headers).json()
    assert feed["active_topic"] == "计算机科学"
    assert feed["items"]
    assert all(item["topic"] == "计算机科学" for item in feed["items"])

    cleared = _set_active(client, headers, None)
    assert cleared.status_code == 200
    assert cleared.json()["preferences"]["active_topic"] is None
    mixed = client.get("/api/feed?limit=20", headers=headers).json()
    assert len({item["topic"] for item in mixed["items"]}) > 1


def test_explicit_topic_changes_and_persists(client, auth):
    headers = auth["headers"]
    client.put("/api/auth/preferences", headers=headers, json={"active_topic": "心理学"})
    search = client.get("/api/feed?limit=20", headers=headers).json()
    assert all(item["topic"] == "心理学" for item in search["items"])

    next_feed = client.get("/api/feed?limit=20", headers=headers).json()
    assert next_feed["active_topic"] == "心理学"
    assert all(item["topic"] == "心理学" for item in next_feed["items"])


def test_goal_locks_domain(client, auth):
    headers = auth["headers"]
    goal = client.post("/api/learning/goal", headers=headers, json={"goal": "我想学习计算机科学"})
    assert goal.status_code == 200
    assert goal.json()["domain"] == "计算机科学"

    me = client.get("/api/auth/me", headers=headers).json()
    assert me["preferences"]["active_topic"] == "我想学习计算机科学"

    feed = client.get("/api/feed?limit=20", headers=headers).json()
    assert feed["active_topic"] == "我想学习计算机科学"


def test_search_respects_active_topic(client, auth):
    headers = auth["headers"]
    _set_active(client, headers, "计算机科学")
    search = client.get("/api/feed?limit=20&q=熵", headers=headers).json()
    assert search["items"] == []
    assert search["active_topic"] == "计算机科学"
