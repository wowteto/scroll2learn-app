import json
import sys

from fastapi.testclient import TestClient

from app.main import app


def show(label, response):
    text = response.text[:300]
    print(f"{label}: HTTP {response.status_code} {text}")


with TestClient(app) as client:
    show("health", client.get("/api/health"))
    auth = client.post("/api/auth/anonymous")
    show("anonymous", auth)
    if auth.status_code != 200:
        sys.exit(1)
    token = auth.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    show("me", client.get("/api/auth/me", headers=headers))
    feed = client.get("/api/feed?limit=6", headers=headers)
    show("feed", feed)
    if feed.status_code != 200:
        sys.exit(1)
    payload = feed.json()
    print("feed items:", len(payload["items"]), "next:", payload["next_cursor"])
    if not payload["items"]:
        sys.exit("no feed items")
    post_id = payload["items"][0]["id"]
    print("first post:", payload["items"][0]["title"])

    detail = client.get(f"/api/posts/{post_id}", headers=headers)
    show("detail", detail)
    comments = client.get(f"/api/posts/{post_id}/comments", headers=headers)
    print("comments:", comments.status_code, len(comments.json().get("comments", [])))

    comment = client.post(
        f"/api/posts/{post_id}/comments",
        headers=headers,
        json={"body": "我想知道这个概念和一个反例之间的关系，@阿疑 你怎么看？"},
    )
    show("comment", comment)
    if comment.status_code == 200:
        print("ai replies:", len(comment.json()["ai_replies"]))

    quiz_node = detail.json()["knowledge_nodes"][0]
    if quiz_node.get("quiz"):
        result = client.post(
            "/api/learning/quiz",
            headers=headers,
            json={"node_id": quiz_node["id"], "answers": [quiz_node["quiz"]["answer"]], "post_id": post_id},
        )
        show("quiz", result)

    goal = client.post("/api/learning/goal", headers=headers, json={"goal": "我想学习计算机科学"})
    show("goal", goal)
    dash = client.get("/api/learning/dashboard", headers=headers)
    show("dashboard", dash)
    notes = client.get("/api/notifications", headers=headers)
    show("notifications", notes)
    admin = client.get("/api/admin/stats", headers={**headers, "X-Admin-Token": "dev-admin-token"})
    show("admin", admin)
    print("SMOKE OK")
