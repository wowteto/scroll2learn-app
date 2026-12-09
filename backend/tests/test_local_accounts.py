from __future__ import annotations

import pytest

from app import deps
from app.deps import is_loopback
from app.models import User


def _register(client, handle="local_user", password="correct-horse-8", **overrides):
    payload = {
        "handle": handle,
        "password": password,
        "display_name": "本机用户",
        "accept_privacy": True,
        "accept_terms": True,
        "accept_refund": True,
        **overrides,
    }
    return client.post("/api/auth/local/register", json=payload)


def test_local_register_and_login(client):
    response = _register(client)
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["account_type"] == "local"
    assert body["user"]["email"] is None
    assert body["user"]["email_verified"] is True
    assert body["verification"]["local_account"] is True

    login = client.post("/api/auth/local/login", json={"handle": "local_user", "password": "correct-horse-8"})
    assert login.status_code == 200
    assert login.json()["user"]["handle"] == "local_user"


def test_local_register_is_case_insensitive_and_unique(client):
    _register(client, handle="MixedCase")
    duplicate = _register(client, handle="mixedcase")
    assert duplicate.status_code == 409


def test_local_login_wrong_password(client):
    _register(client)
    response = client.post("/api/auth/local/login", json={"handle": "local_user", "password": "wrong-password"})
    assert response.status_code == 401


def test_local_register_validates_input(client):
    bad_handle = _register(client, handle="bad-name!")
    assert bad_handle.status_code == 400

    short_password = _register(client, handle="okname", password="short")
    assert short_password.status_code == 422  # 字段级最小长度

    no_legal = _register(client, handle="legal_user", accept_privacy=False)
    assert no_legal.status_code == 400


def test_local_account_requires_ground_truth_legal(client):
    response = _register(client, accept_terms=False)
    assert response.status_code == 400
    assert "条款" in response.json()["detail"]


def test_local_register_blocked_off_loopback(client, monkeypatch):
    monkeypatch.setattr(deps, "LOCAL_HOSTS", set())
    response = _register(client, handle="remote_user")
    assert response.status_code == 403
    assert "本机" in response.json()["detail"]


def test_is_loopback_helper():
    from types import SimpleNamespace

    assert is_loopback(SimpleNamespace(client=SimpleNamespace(host="127.0.0.1")))
    assert not is_loopback(SimpleNamespace(client=SimpleNamespace(host="203.0.113.7")))


def test_local_account_cannot_use_email_login(client):
    _register(client)
    response = client.post("/api/auth/login", json={"email": "local_user", "password": "correct-horse-8"})
    assert response.status_code == 401


def test_local_user_has_profile_and_token_works(client):
    body = _register(client).json()
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    payload = me.json()
    assert payload["account_type"] == "local"
    assert payload["profile"]["display_name"] == "本机用户"


def test_local_register_does_not_touch_email_accounts(client):
    email_user = client.post(
        "/api/auth/register",
        json={
            "email": "email@example.com",
            "password": "correct-horse-8",
            "display_name": "邮箱用户",
            "accept_privacy": True,
            "accept_terms": True,
            "accept_refund": True,
        },
    )
    assert email_user.status_code == 200
    local = _register(client)
    assert local.status_code == 200
    with_dbs = User
    _ = with_dbs
