from __future__ import annotations

from sqlalchemy import select

from app.database import SessionLocal
from app.models import User
from app.passwords import verify_password


def _register(client, **overrides):
    payload = {
        "email": "learner@example.com",
        "password": "correct-horse-8",
        "display_name": "小刷",
        "accept_privacy": True,
        "accept_terms": True,
        "accept_refund": True,
        **overrides,
    }
    return client.post("/api/auth/register", json=payload)


def test_register_login_and_profile(client):
    response = _register(client)
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["account_type"] == "email"
    assert body["user"]["email"] == "learner@example.com"
    assert "password_hash" not in response.text
    assert body["user"]["legal_acceptances"]["privacy"]

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "learner@example.com"))
    assert user is not None
    assert user.password_hash and user.password_hash.startswith("scrypt$")
    assert verify_password("correct-horse-8", user.password_hash)
    assert not verify_password("wrong-password", user.password_hash)

    login = client.post(
        "/api/auth/login",
        json={"email": "LEARNER@EXAMPLE.COM", "password": "correct-horse-8"},
    )
    assert login.status_code == 200
    assert login.json()["user"]["id"] == body["user"]["id"]


def test_register_validation_and_duplicate(client):
    assert _register(client, email="bad-email").status_code == 400
    assert _register(client, password="short").status_code == 400
    assert _register(client, accept_privacy=False).status_code == 400
    assert _register(client, accept_terms=False).status_code == 400
    assert _register(client, accept_refund=False).status_code == 400
    assert _register(client).status_code == 200
    assert _register(client).status_code == 409


def test_login_wrong_password_is_generic(client):
    _register(client)
    wrong = client.post(
        "/api/auth/login",
        json={"email": "learner@example.com", "password": "wrong-password"},
    )
    assert wrong.status_code == 401
    assert wrong.json()["detail"] == "邮箱或密码不正确"

    unknown = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "wrong-password"},
    )
    assert unknown.status_code == 401
    assert unknown.json()["detail"] == "邮箱或密码不正确"


def test_anonymous_upgrade_preserves_user_and_data(client):
    auth = client.post("/api/auth/anonymous").json()
    headers = {"Authorization": f"Bearer {auth['access_token']}"}
    user_id = auth["user"]["id"]

    feed = client.get("/api/feed?limit=1", headers=headers).json()
    client.post(
        f"/api/posts/{feed['items'][0]['id']}/view",
        headers=headers,
        json={"progress": 0.4},
    )
    dashboard_before = client.get("/api/learning/dashboard", headers=headers).json()
    events_before = dashboard_before["stats"]["events"]
    assert events_before >= 1

    upgrade = client.post(
        "/api/auth/upgrade",
        headers=headers,
        json={
            "email": "anonymous-upgraded@example.com",
            "password": "correct-horse-8",
            "display_name": "升级用户",
            "accept_privacy": True,
            "accept_terms": True,
            "accept_refund": True,
        },
    )
    assert upgrade.status_code == 200
    upgraded = upgrade.json()["user"]
    assert upgraded["id"] == user_id
    assert upgraded["account_type"] == "email"
    assert upgraded["email"] == "anonymous-upgraded@example.com"

    dashboard_after = client.get("/api/learning/dashboard", headers=headers).json()
    assert dashboard_after["stats"]["events"] >= events_before

    login = client.post(
        "/api/auth/login",
        json={"email": "anonymous-upgraded@example.com", "password": "correct-horse-8"},
    )
    assert login.status_code == 200
    assert login.json()["user"]["id"] == user_id


def test_upgrade_duplicate_email_keeps_anonymous_data(client, second_auth):
    tenant = _register(client, email="taken@example.com").json()
    anonymous = client.post("/api/auth/anonymous").json()
    response = client.post(
        "/api/auth/upgrade",
        headers={"Authorization": f"Bearer {anonymous['access_token']}"},
        json={
            "email": "taken@example.com",
            "password": "correct-horse-8",
            "accept_privacy": True,
            "accept_terms": True,
            "accept_refund": True,
        },
    )
    assert response.status_code == 409
    me = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {anonymous['access_token']}"},
    ).json()
    assert me["id"] == anonymous["user"]["id"]
    assert me["account_type"] == "anonymous"


def test_delete_account_cascades(client):
    auth = _register(client).json()
    headers = {"Authorization": f"Bearer {auth['access_token']}"}
    deleted = client.delete("/api/auth/me", headers=headers)
    assert deleted.status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    with SessionLocal() as db:
        assert db.scalar(select(User).where(User.email == "learner@example.com")) is None
