import json

import httpx
import pytest

from app.config import get_settings
from app.providers import registry
from app.providers.openai_compat import OpenAICompatProvider
from app.providers.ollama import OllamaProvider
from app.services import memory


@pytest.fixture(autouse=True)
def clear_model(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_embedding_model", "")
    yield


def test_remote_embedding_is_used_when_model_configured(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_embedding_model", "text-embedding-test")
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        body = json.loads(request.content)
        seen["model"] = body.get("model")
        return httpx.Response(200, json={"data": [{"embedding": [3.0, 4.0, 0.0]}]})

    provider = OpenAICompatProvider(
        {"kind": "openai", "base_url": "https://api.example/v1", "api_key": "k", "model": "m"}
    )
    provider.transport = httpx.MockTransport(handler)
    monkeypatch.setattr(registry, "active", lambda: provider)

    vector, model = memory.embed_with_model("概率 直觉")
    assert model == "openai:text-embedding-test"
    assert len(vector) == 3
    assert vector == [0.6, 0.8, 0.0]
    assert seen["url"].endswith("/embeddings")
    assert seen["model"] == "text-embedding-test"


def test_ollama_embedding_endpoint(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_embedding_model", "nomic-embed-text")
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        return httpx.Response(200, json={"embedding": [0.0, 5.0]})

    provider = OllamaProvider({"kind": "ollama", "base_url": "http://127.0.0.1:11434", "model": "llama3.2"})
    provider.transport = httpx.MockTransport(handler)
    monkeypatch.setattr(registry, "active", lambda: provider)

    vector, model = memory.embed_with_model("hi")
    assert model == "ollama:nomic-embed-text"
    assert vector == [0.0, 1.0]
    assert seen["url"].endswith("/api/embeddings")


def test_falls_back_to_hash_on_error(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_embedding_model", "bad-model")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "boom"})

    provider = OpenAICompatProvider(
        {"kind": "openai", "base_url": "https://api.example/v1", "api_key": "k", "model": "m"}
    )
    provider.transport = httpx.MockTransport(handler)
    monkeypatch.setattr(registry, "active", lambda: provider)

    vector, model = memory.embed_with_model("概率")
    assert model == "hash128"
    assert len(vector) == memory.EMBED_DIM


def test_anthropic_provider_falls_back_to_hash(monkeypatch):
    from app.providers.anthropic import AnthropicProvider

    monkeypatch.setattr(get_settings(), "ai_embedding_model", "claude-embed")
    provider = AnthropicProvider({"kind": "anthropic", "model": "claude-x", "api_key": "k"})
    monkeypatch.setattr(registry, "active", lambda: provider)

    vector, model = memory.embed_with_model("概率")
    assert model == "hash128"
    assert len(vector) == memory.EMBED_DIM


def test_offline_provider_falls_back_to_hash(monkeypatch):
    from app.providers.offline import OfflineProvider

    monkeypatch.setattr(get_settings(), "ai_embedding_model", "any")
    monkeypatch.setattr(registry, "active", lambda: OfflineProvider("offline"))
    vector, model = memory.embed_with_model("概率")
    assert model == "hash128"


def test_record_event_stores_real_model_and_dimension(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_embedding_model", "emb-model")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"embedding": [1.0, 0.0]}]})

    provider = OpenAICompatProvider(
        {"kind": "openai", "base_url": "https://api.example/v1", "api_key": "k", "model": "m"}
    )
    provider.transport = httpx.MockTransport(handler)
    monkeypatch.setattr(registry, "active", lambda: provider)

    from app.database import SessionLocal
    from app.models import MemoryEvent, User

    with SessionLocal() as db:
        db.add(User(id="u-embed", handle="embed-test", account_type="anonymous", is_anonymous=True))
        db.flush()
        event = memory.record_event(db, "u-embed", "chat", "用户喜欢例子")
        db.commit()
        stored = db.get(MemoryEvent, event.id)
    assert stored.embedding_model == "openai:emb-model"
    assert len(stored.embedding) == 2
