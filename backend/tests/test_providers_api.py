from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app import local_settings
from app.deps import PLACEHOLDER_TOKENS, require_local_owner


@pytest.fixture(autouse=True)
def clean_local():
    local_settings.clear_all()
    yield
    local_settings.clear_all()


def _fake_request(host: str):
    return SimpleNamespace(client=SimpleNamespace(host=host))


def test_provider_list_starts_empty(client):
    response = client.get("/api/providers")
    assert response.status_code == 200
    body = response.json()
    assert body["local"]["providers"] == []
    assert body["effective"]["offline"] is True


def test_create_provider_masks_key(client):
    response = client.post(
        "/api/providers",
        json={"kind": "openai", "label": "Groq", "base_url": "https://api.groq.com/openai/v1", "api_key": "gsk_user_secret_1234", "model": "openai/gpt-oss-20b"},
    )
    assert response.status_code == 200
    body = response.json()
    entry = body["local"]["providers"][0]
    assert entry["key_set"] is True
    assert entry["key_hint"] == "…1234"
    assert "gsk_user_secret_1234" not in response.text
    assert body["local"]["active_provider_id"] == entry["id"]
    assert body["effective"]["kind"] == "openai"
    assert body["effective"]["offline"] is False


def test_multiple_providers_and_activation(client):
    first = client.post(
        "/api/providers",
        json={"kind": "openai", "label": "A", "api_key": "key-aaaa-1111", "model": "m-a"},
    ).json()
    second = client.post(
        "/api/providers",
        json={"kind": "anthropic", "label": "B", "api_key": "key-bbbb-2222", "model": "claude-x", "activate": False},
    ).json()

    providers = second["local"]["providers"]
    assert len(providers) == 2
    active_id = second["local"]["active_provider_id"]
    assert active_id == first["local"]["providers"][0]["id"]

    second_id = providers[1]["id"]
    activated = client.post(f"/api/providers/{second_id}/activate", json={}).json()
    assert activated["local"]["active_provider_id"] == second_id
    assert activated["effective"]["kind"] == "anthropic"
    assert activated["effective"]["model"] == "claude-x"


def test_model_switch_on_activate(client):
    created = client.post(
        "/api/providers",
        json={"kind": "openai", "api_key": "key-cccc-3333", "model": "model-one"},
    ).json()
    provider_id = created["local"]["providers"][0]["id"]
    switched = client.post(f"/api/providers/{provider_id}/activate", json={"model": "model-two"}).json()
    assert switched["local"]["providers"][0]["model"] == "model-two"
    assert switched["local"]["active_model"] == "model-two"


def test_update_keeps_key_when_omitted(client):
    created = client.post(
        "/api/providers",
        json={"kind": "openai", "api_key": "key-dddd-4444", "model": "m1"},
    ).json()
    provider_id = created["local"]["providers"][0]["id"]
    updated = client.put(f"/api/providers/{provider_id}", json={"model": "m2"}).json()
    entry = updated["local"]["providers"][0]
    assert entry["model"] == "m2"
    assert entry["key_hint"] == "…4444"
    assert "key-dddd-4444" not in updated.__str__()


def test_delete_active_falls_back(client):
    first = client.post("/api/providers", json={"kind": "openai", "api_key": "key-eeee-5555", "model": "m1"}).json()
    second = client.post(
        "/api/providers",
        json={"kind": "ollama", "model": "llama3.2", "activate": False},
    ).json()
    active_id = first["local"]["active_provider_id"]
    response = client.delete(f"/api/providers/{active_id}")
    assert response.status_code == 200
    body = response.json()
    assert len(body["local"]["providers"]) == 1
    assert body["local"]["active_provider_id"] == body["local"]["providers"][0]["id"]
    assert body["effective"]["kind"] == "ollama"


def test_delete_all_returns_offline(client):
    created = client.post("/api/providers", json={"kind": "openai", "api_key": "key-ffff-6666"}).json()
    provider_id = created["local"]["providers"][0]["id"]
    body = client.delete(f"/api/providers/{provider_id}").json()
    assert body["local"]["providers"] == []
    assert body["effective"]["offline"] is True


def test_ollama_needs_no_key(client):
    response = client.post("/api/providers", json={"kind": "ollama", "model": "llama3.2"})
    assert response.status_code == 200
    assert response.json()["local"]["providers"][0]["key_set"] is False


def test_openai_requires_key(client):
    response = client.post("/api/providers", json={"kind": "openai", "model": "gpt-4o-mini"})
    assert response.status_code == 400
    assert "API Key" in response.json()["detail"]


def test_ssrf_guard_rejects_metadata_and_scheme(client):
    bad_scheme = client.post(
        "/api/providers", json={"kind": "openai", "api_key": "k-123456", "base_url": "file:///etc/passwd"}
    )
    assert bad_scheme.status_code == 400

    metadata = client.post(
        "/api/providers",
        json={"kind": "openai", "api_key": "k-123456", "base_url": "http://169.254.169.254/latest/meta-data"},
    )
    assert metadata.status_code == 400
    assert "元数据" in metadata.json()["detail"]


def test_timeout_is_clamped(client):
    response = client.post(
        "/api/providers",
        json={"kind": "openai", "api_key": "k-123456", "model": "m", "timeout_seconds": 1},
    )
    assert response.status_code == 422


def test_test_endpoint_requires_ajax_header(client):
    created = client.post("/api/providers", json={"kind": "openai", "api_key": "k-123456", "model": "m"}).json()
    provider_id = created["local"]["providers"][0]["id"]
    missing = client.post(f"/api/providers/{provider_id}/test")
    assert missing.status_code == 400
    assert "X-Requested-With" in missing.json()["detail"]


def test_test_endpoint_reports_network_error_without_leaking_key(client):
    created = client.post(
        "/api/providers",
        json={"kind": "openai", "api_key": "key-zzzz-9999", "base_url": "http://127.0.0.1:9/v1", "model": "m", "timeout_seconds": 5},
    ).json()
    provider_id = created["local"]["providers"][0]["id"]
    response = client.post(
        f"/api/providers/{provider_id}/test",
        headers={"X-Requested-With": "shuaxue"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is False
    assert body["error_kind"] in {"network", "timeout"}
    assert "key-zzzz-9999" not in response.text
    assert "traceback" not in response.text.lower()


def test_kinds_catalog(client):
    response = client.get("/api/providers/kinds")
    assert response.status_code == 200
    kinds = {item["kind"] for item in response.json()["kinds"]}
    assert kinds == {"openai", "anthropic", "ollama", "offline"}


def test_unknown_provider_returns_404(client):
    assert client.delete("/api/providers/p_nope").status_code == 404
    assert client.post("/api/providers/p_nope/activate", json={}).status_code == 404


def test_remote_host_needs_real_admin_token(monkeypatch, tmp_path):
    from app import deps
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "allow_remote_setup", False)
    monkeypatch.setattr(deps, "OWNER_TOKEN_FILE", tmp_path / "owner_token.txt")

    settings = get_settings()
    monkeypatch.setattr(settings, "admin_token", "dev-admin-token")
    with pytest.raises(HTTPException) as exc:
        require_local_owner(_fake_request("203.0.113.9"), "dev-admin-token")
    assert exc.value.status_code == 403

    monkeypatch.setattr(settings, "admin_token", "real-rotated-token")
    assert require_local_owner(_fake_request("203.0.113.9"), "real-rotated-token") is None
    with pytest.raises(HTTPException):
        require_local_owner(_fake_request("203.0.113.9"), "wrong")


def test_loopback_is_allowed():
    assert require_local_owner(_fake_request("127.0.0.1"), None) is None
    assert "dev-admin-token" in PLACEHOLDER_TOKENS


def test_status_endpoint_has_no_key_hint(client):
    client.post("/api/providers", json={"kind": "openai", "api_key": "key-status-1234", "model": "m"})
    response = client.get("/api/ai/status")
    body = response.json()
    assert "key_hint" not in body
    assert body["offline"] is False
    assert body["source"] == "local"


def test_broken_config_reports_offline(client):
    local_settings.config_path().write_text("not json", encoding="utf-8")
    body = client.get("/api/providers").json()
    assert body["local"]["broken"] is True
    assert body["effective"]["offline"] is True


def test_ai_chat_uses_active_provider(client, monkeypatch):
    from app.services import ai

    created = client.post(
        "/api/providers",
        json={"kind": "openai", "api_key": "key-chat-7777", "base_url": "https://api.example.test/v1", "model": "m"},
    ).json()
    _ = created
    provider = ai.resolve_provider()
    assert provider.kind == "openai"
    assert provider.model == "m"


def test_probe_of_offline_provider_returns_offline(client):
    client.post("/api/providers", json={"kind": "offline"})
    from app.services import ai

    result = asyncio.run(ai.probe())
    assert result["ok"] is False
    assert result["error_kind"] == "offline"
