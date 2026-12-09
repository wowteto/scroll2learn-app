import json
import os

os.environ["DATABASE_URL"] = "sqlite:///./cf_e2e.db"
os.environ["AI_PROVIDER"] = "cloudflare"
os.environ["JWT_SECRET"] = "cf-e2e-only"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


with TestClient(app) as client:
    auth = client.post("/api/auth/anonymous").json()
    headers = {"Authorization": f"Bearer {auth['access_token']}"}
    feed = client.get("/api/feed?limit=3", headers=headers).json()
    item = feed["items"][0]
    detail = client.get(f"/api/posts/{item['id']}", headers=headers).json()
    author = detail["author"]["key"]
    response = client.post(
        f"/api/posts/{item['id']}/comments",
        headers=headers,
        json={"body": f"@阿疑 用一句话解释这篇的核心，并举一个反例。也请{author}补充边界条件。"},
    )
    body = response.json()
    result = {
        "status": response.status_code,
        "post": item["title"],
        "author": author,
        "ai_mode": body.get("ai_mode"),
        "reply_count": len(body.get("ai_replies", [])),
        "personas": [reply["persona"]["key"] for reply in body.get("ai_replies", [])],
        "bodies": [reply["body"][:160] for reply in body.get("ai_replies", [])],
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
