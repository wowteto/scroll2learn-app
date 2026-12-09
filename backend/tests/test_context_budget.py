from __future__ import annotations

from app.config import get_settings
from app.services.ai import TRUNCATION_NOTE, estimate_tokens, parse_json_object, trim_messages


def test_small_prompt_is_untouched():
    messages = [
        {"role": "system", "content": "你是老师"},
        {"role": "user", "content": "解释一下概率"},
    ]
    safe, trimmed = trim_messages(messages)
    assert trimmed is False
    assert safe == messages


def test_single_oversized_message_is_truncated():
    settings = get_settings()
    huge = "字" * (settings.ai_message_max_chars + 5000)
    safe, trimmed = trim_messages([{"role": "user", "content": huge}])
    assert trimmed is True
    assert len(safe) == 1
    assert safe[0]["content"].endswith(TRUNCATION_NOTE)
    assert len(safe[0]["content"]) <= settings.ai_message_max_chars


def test_long_history_drops_oldest_and_keeps_system_and_last():
    settings = get_settings()
    history = [{"role": "system", "content": "规则"}]
    for i in range(30):
        history.append({"role": "user" if i % 2 == 0 else "assistant", "content": "长" * 900})
    history.append({"role": "user", "content": "最后一个问题"})

    budget = 600
    safe, trimmed = trim_messages(history, budget_tokens=budget)
    assert trimmed is True
    assert safe[0] == {"role": "system", "content": "规则"}
    assert safe[-1]["content"] == "最后一个问题"
    total = sum(estimate_tokens(m["content"]) for m in safe)
    assert total <= budget


def test_budget_can_be_overridden_per_call():
    messages = [{"role": "user", "content": "字" * 3000}]
    safe, trimmed = trim_messages(messages, budget_tokens=100, max_chars=10_000)
    assert trimmed is True
    assert sum(estimate_tokens(m["content"]) for m in safe) <= 100


def test_system_message_cap_is_smaller_than_user():
    settings = get_settings()
    system = {"role": "system", "content": "系" * 5000}
    safe, trimmed = trim_messages([system, {"role": "user", "content": "问题"}])
    assert trimmed is True
    assert len(safe[0]["content"]) <= 2000


def test_no_messages_falls_back_to_user_turn():
    safe, trimmed = trim_messages([])
    assert len(safe) == 1
    assert safe[0]["role"] == "user"


def test_trim_is_applied_by_chat(monkeypatch):
    """chat() 必须用裁剪后的消息调用 Provider，而不是原始超长消息。"""
    from app.providers import registry
    from app.providers.base import BaseProvider, ProviderReply
    from app.services import ai

    seen: dict = {}

    class Capture(BaseProvider):
        kind = "openai"

        async def chat(self, messages, *, max_tokens, temperature, json_mode=False):
            seen["len"] = len(messages)
            seen["chars"] = sum(len(m["content"]) for m in messages)
            return ProviderReply(text="ok", model="m", tokens_in=1, tokens_out=1)

    monkeypatch.setattr(registry, "active", lambda: Capture({"kind": "openai", "model": "m", "api_key": "k"}))

    messages = [{"role": "user", "content": "超" * 20000}]
    import asyncio

    result = asyncio.run(ai.chat("post", messages))
    assert result.success is True
    assert seen["chars"] <= get_settings().ai_message_max_chars + 100
