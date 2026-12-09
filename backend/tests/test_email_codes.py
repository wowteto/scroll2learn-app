from __future__ import annotations


def _register(client, **overrides):
    payload = {
        "email": "codes@example.com",
        "password": "correct-horse-8",
        "display_name": "验证码用户",
        "accept_privacy": True,
        "accept_terms": True,
        "accept_refund": True,
        **overrides,
    }
    return client.post("/api/auth/register", json=payload)


def test_register_returns_dev_verification_code(client):
    response = _register(client)
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email_verified"] is False
    assert body["verification"]["required"] is True
    assert body["verification"].get("dev_code")

    headers = {"Authorization": f"Bearer {body['access_token']}"}
    confirm = client.post(
        "/api/auth/verify/confirm",
        headers=headers,
        json={"code": body["verification"]["dev_code"]},
    )
    assert confirm.status_code == 200
    me = client.get("/api/auth/me", headers=headers).json()
    assert me["email_verified"] is True


def test_email_verification_code_resend_and_wrong_code(client):
    auth = _register(client).json()
    headers = {"Authorization": f"Bearer {auth['access_token']}"}
    resend = client.post("/api/auth/verify/request", headers=headers)
    assert resend.status_code == 200
    assert resend.json().get("dev_code")

    wrong = client.post("/api/auth/verify/confirm", headers=headers, json={"code": "000000"})
    assert wrong.status_code == 400
    correct = client.post(
        "/api/auth/verify/confirm",
        headers=headers,
        json={"code": resend.json()["dev_code"]},
    )
    assert correct.status_code == 200


def test_password_reset_flow(client):
    auth = _register(client, email="reset@example.com").json()
    request = client.post("/api/auth/password-reset/request", json={"email": "reset@example.com"})
    assert request.status_code == 200
    assert request.json().get("dev_code")

    confirm = client.post(
        "/api/auth/password-reset/confirm",
        json={
            "email": "reset@example.com",
            "code": request.json()["dev_code"],
            "new_password": "new-correct-horse-9",
        },
    )
    assert confirm.status_code == 200

    old_login = client.post(
        "/api/auth/login",
        json={"email": "reset@example.com", "password": "correct-horse-8"},
    )
    assert old_login.status_code == 401
    new_login = client.post(
        "/api/auth/login",
        json={"email": "reset@example.com", "password": "new-correct-horse-9"},
    )
    assert new_login.status_code == 200
    assert new_login.json()["user"]["email_verified"] is True


def test_reset_request_unknown_email_is_generic(client):
    response = client.post("/api/auth/password-reset/request", json={"email": "nobody@example.com"})
    assert response.status_code == 200
    assert "如果这个邮箱存在" in response.json()["message"]
    assert "dev_code" not in response.json()
