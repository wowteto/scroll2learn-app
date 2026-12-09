from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from app import local_settings
from app.config import get_settings
from app.providers import registry
from app.providers.anthropic import AnthropicProvider
from app.providers.base import ProviderError
from app.providers.ollama import OllamaProvider
from app.providers.openai_compat import OpenAICompatProvider
from app.providers.registry import build


def run(coro):
    return asyncio.run(coro)


def mock(handler):
    return httpx.MockTransport(handler)


# ---------- OpenAI-compatible ----------


def test_openai_payload_reasoning_low_for_gpt_oss(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_reasoning_effort", "low")
    provider = OpenAICompatProvider({"kind": "openai", "model": "openai/gpt-oss-20b", "api_key": "k"})
    payload = provider.payload(
        [{"role": "user", "content": "hi"}], max_tokens=10, temperature=0, json_mode=False
    )
    assert payload["reasoning_effort"] == "low"
    assert "chat_template_kwargs" not in payload


def test_openai_cloudflare_qwen_disables_thinking():
    provider = OpenAICompatProvider(
        {
            "kind": "openai",
            "base_url": "https://api.cloudflare.com/client/v4/accounts/x/ai/v1",
            "model": "@cf/qwen/qwen3.8-27b",
            "api_key": "k",
        }
    )
    payload = provider.payload([{"role": "user", "content": "hi"}], max_tokens=10, temperature=0, json_mode=False)
    assert payload["chat_template_kwargs"] == {"enable_thinking": False}


def test_openai_chat_parses_usage():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "model": "gpt-4o-mini",
                "choices": [{"message": {"content": "你好"}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 12, "completion_tokens": 3},
            },
        )

    provider = OpenAICompatProvider({"kind": "openai", "model": "gpt-4o-mini", "api_key": "k"})
    provider.transport = mock(handler)
    reply = run(provider.chat([{"role": "user", "content": "hi"}], max_tokens=10, temperature=0))
    assert reply.text == "你好"
    assert reply.tokens_in == 12
    assert reply.tokens_out == 3


def test_openai_json_mode_falls_back_when_unsupported(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_max_retries", 1)
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append(body)
        if "response_format" in body:
            return httpx.Response(400, json={"error": {"message": "response_format unsupported"}})
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "{\"ok\": true}"}}], "usage": {}},
        )

    provider = OpenAICompatProvider({"kind": "openai", "model": "m", "api_key": "k"})
    provider.transport = mock(handler)
    reply = run(provider.chat([{"role": "user", "content": "hi"}], max_tokens=10, temperature=0, json_mode=True))
    assert reply.text.startswith("{")
    assert len(seen) == 2
    assert "response_format" in seen[0] and "response_format" not in seen[1]


def test_openai_auth_error_is_normalized_and_redacted():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "Invalid API Key sk-secret-value"}})

    provider = OpenAICompatProvider({"kind": "openai", "model": "m", "api_key": "sk-secret-value"})
    provider.transport = mock(handler)
    with pytest.raises(ProviderError) as exc:
        run(provider.chat([{"role": "user", "content": "hi"}], max_tokens=10, temperature=0))
    assert exc.value.kind == "auth"
    assert "sk-secret-value" not in exc.value.message


def test_openai_timeout_is_normalized():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("boom", request=request)

    provider = OpenAICompatProvider({"kind": "openai", "model": "m", "api_key": "k", "timeout_seconds": 5})
    provider.transport = mock(handler)
    with pytest.raises(ProviderError) as exc:
        run(provider.chat([{"role": "user", "content": "hi"}], max_tokens=10, temperature=0))
    assert exc.value.kind == "timeout"


def test_openai_stream_yields_deltas():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b'data: {"choices":[{"delta":{"content":"A"}}]}\n\ndata: {"choices":[{"delta":{"content":"B"}}]}\n\ndata: [DONE]\n\n',
            headers={"content-type": "text/event-stream"},
        )

    provider = OpenAICompatProvider({"kind": "openai", "model": "m", "api_key": "k"})
    provider.transport = mock(handler)

    async def collect():
        return [chunk async for chunk in provider.stream([{"role": "user", "content": "hi"}], max_tokens=10, temperature=0)]

    assert run(collect()) == ["A", "B"]


def test_openai_probe_makes_exactly_one_request():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json={"choices": [{"message": {"content": "OK"}}], "usage": {}})

    provider = OpenAICompatProvider({"kind": "openai", "model": "m", "api_key": "k"})
    provider.transport = mock(handler)
    result = run(provider.probe())
    assert result["ok"] is True
    assert calls["n"] == 1


# ---------- Anthropic ----------


def test_anthropic_payload_extracts_system():
    provider = AnthropicProvider({"kind": "anthropic", "model": "claude-x", "api_key": "k"})
    payload = provider.payload(
        [
            {"role": "system", "content": "你是老师"},
            {"role": "user", "content": "解释一下"},
            {"role": "user", "content": "再简单点"},
        ],
        max_tokens=100,
        temperature=0.3,
        json_mode=False,
    )
    assert payload["system"] == "你是老师"
    assert len(payload["messages"]) == 1
    assert "不能带两连" not in str(payload["messages"])
    assert payload["messages"][0]["role"] == "user"
    assert "再简单点" in payload["messages"][0]["content"]
    assert "response_format" not in payload


def test_anthropic_headers_and_parse():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["headers"] = dict(request.headers)
        return httpx.Response(
            200,
            json={
                "model": "claude-x",
                "content": [{"type": "text", "text": "答案"}],
                "usage": {"input_tokens": 7, "output_tokens": 2},
            },
        )

    provider = AnthropicProvider({"kind": "anthropic", "model": "claude-x", "api_key": "anth-key"})
    provider.transport = mock(handler)
    reply = run(provider.chat([{"role": "user", "content": "hi"}], max_tokens=10, temperature=0))
    assert reply.text == "答案"
    assert reply.tokens_in == 7
    assert seen["headers"]["x-api-key"] == "anth-key"
    assert seen["headers"]["anthropic-version"] == "2023-06-01"
    assert "authorization" not in seen["headers"]


def test_anthropic_missing_model_is_model_error():
    provider = AnthropicProvider({"kind": "anthropic", "model": "", "api_key": "k"})
    with pytest.raises(ProviderError) as exc:
        run(provider.chat([{"role": "user", "content": "hi"}], max_tokens=10, temperature=0))
    assert exc.value.kind == "model_not_found"


def test_anthropic_stream_deltas():
    chunks = (
        'event: content_block_delta\ndata: {"type":"content_block_delta","delta":{"type":"text_delta","text":"你"}}\n\n'
        'event: content_block_delta\ndata: {"type":"content_block_delta","delta":{"type":"text_delta","text":"好"}}\n\n'
        'event: message_stop\ndata: {"type":"message_stop"}\n\n'
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=chunks.encode("utf-8"),
            headers={"content-type": "text/event-stream"},
        )

    provider = AnthropicProvider({"kind": "anthropic", "model": "claude-x", "api_key": "k"})
    provider.transport = mock(handler)

    async def collect():
        return [chunk async for chunk in provider.stream([{"role": "user", "content": "hi"}], max_tokens=10, temperature=0)]

    assert run(collect()) == ["你", "好"]


# ---------- Ollama ----------


def test_ollama_payload_and_parse():
    provider = OllamaProvider({"kind": "ollama", "base_url": "http://127.0.0.1:11434", "model": "llama3.2"})
    payload = provider.payload([{"role": "user", "content": "hi"}], max_tokens=32, temperature=0.2, json_mode=True)
    assert payload["options"]["num_predict"] == 32
    assert payload["format"] == "json"
    assert payload["stream"] is False

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url).endswith("/api/chat")
        return httpx.Response(
            200,
            json={"model": "llama3.2", "message": {"content": "嗨"}, "prompt_eval_count": 5, "eval_count": 2},
        )

    provider.transport = mock(handler)
    reply = run(provider.chat([{"role": "user", "content": "hi"}], max_tokens=32, temperature=0.2))
    assert reply.text == "嗨"
    assert reply.tokens_out == 2
    assert provider.headers().get("Authorization") is None


def test_ollama_stream_ndjson():
    chunks = '{"message":{"content":"A"},"done":false}\n{"message":{"content":"B"},"done":true}\n'

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=chunks.encode("utf-8"),
            headers={"content-type": "application/x-ndjson"},
        )

    provider = OllamaProvider({"kind": "ollama", "model": "llama3.2"})
    provider.transport = mock(handler)

    async def collect():
        return [chunk async for chunk in provider.stream([{"role": "user", "content": "hi"}], max_tokens=10, temperature=0)]

    assert run(collect()) == ["A", "B"]


def test_ollama_probe_reports_missing_model():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"models": [{"name": "qwen2.5:latest"}]})

    provider = OllamaProvider({"kind": "ollama", "model": "llama3.2"})
    provider.transport = mock(handler)
    result = run(provider.probe())
    assert result["ok"] is False
    assert result["error_kind"] == "model_not_found"
    assert "ollama pull" in result["error"]


# ---------- registry ----------


@pytest.fixture(autouse=True)
def clean_local():
    local_settings.clear_all()
    yield
    local_settings.clear_all()


def test_registry_prefers_local_provider(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_provider", "custom")
    monkeypatch.setattr(get_settings(), "ai_api_key", "env-key")
    monkeypatch.setattr(get_settings(), "ai_base_url", "https://env.example/v1")

    local_settings.add_provider(kind="anthropic", api_key="local-key", model="claude-x")
    provider = registry.active()
    assert provider.kind == "anthropic"
    assert provider.api_key == "local-key"


def test_registry_broken_file_goes_offline_instead_of_env(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_provider", "custom")
    monkeypatch.setattr(get_settings(), "ai_api_key", "env-key")
    monkeypatch.setattr(get_settings(), "ai_base_url", "https://env.example/v1")
    local_settings.config_path().write_text("{ not json", encoding="utf-8")

    provider = registry.active()
    assert provider.offline is True
    assert "损坏" in provider.note


def test_registry_env_fallback(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_provider", "custom")
    monkeypatch.setattr(get_settings(), "ai_api_key", "env-key")
    monkeypatch.setattr(get_settings(), "ai_base_url", "https://env.example/v1")
    monkeypatch.setattr(get_settings(), "ai_model", "env-model")

    provider = registry.active()
    assert provider.kind == "openai"
    assert provider.base_url == "https://env.example/v1"
    assert provider.model == "env-model"


def test_registry_offline_provider_selected():
    local_settings.add_provider(kind="offline")
    assert registry.active().offline is True


def test_build_rejects_unknown_kind():
    provider = build({"kind": "nope"})
    assert provider.offline is True
