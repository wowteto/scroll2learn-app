import httpx
import pytest

from app.config import get_settings
from app.providers import registry
from app.providers.offline import OfflineProvider
from app.services import memory


def test_local_ollama_embedding_works_without_chat_provider(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_embedding_model", "nomic-embed-text")
    monkeypatch.setattr(get_settings(), "ai_embedding_base_url", "http://127.0.0.1:11500")
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        return httpx.Response(200, json={"embedding": [2.0, 0.0]})

    provider = OfflineProvider("offline")
    provider.transport = httpx.MockTransport(handler)
    monkeypatch.setattr(registry, "active", lambda: provider)

    vector, model = memory.embed_with_model("概率")
    assert seen["url"] == "http://127.0.0.1:11500/api/embeddings"
    assert vector == [1.0, 0.0]
    assert model == "ollama:nomic-embed-text"


def test_embedding_base_url_defaults_to_ollama(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_embedding_model", "nomic-embed-text")
    monkeypatch.setattr(get_settings(), "ai_embedding_base_url", "")
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        return httpx.Response(404)

    provider = OfflineProvider("offline")
    provider.transport = httpx.MockTransport(handler)
    monkeypatch.setattr(registry, "active", lambda: provider)
    vector, model = memory.embed_with_model("概率")
    assert seen["url"] == "http://127.0.0.1:11434/api/embeddings"
    assert model == "hash128"


def test_openai_with_base_url_still_uses_openai_path(monkeypatch):
    from app.providers.openai_compat import OpenAICompatProvider

    monkeypatch.setattr(get_settings(), "ai_embedding_model", "emb")
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        return httpx.Response(200, json={"data": [{"embedding": [0.0, 3.0]}]})

    provider = OpenAICompatProvider(
        {"kind": "openai", "base_url": "https://api.example/v1", "api_key": "k", "model": "m"}
    )
    provider.transport = httpx.MockTransport(handler)
    monkeypatch.setattr(registry, "active", lambda: provider)
    vector, model = memory.embed_with_model("概率")
    assert seen["url"] == "https://api.example/v1/embeddings"
    assert model == "openai:emb"
