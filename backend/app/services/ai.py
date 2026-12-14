"""AI orchestration: task config, cost accounting, logging and provider calls.

The actual HTTP work lives in `app.providers` (OpenAI-compatible, Anthropic, Ollama).
This module keeps the app-facing surface stable: `chat()`, `stream_chat()`,
`probe()` and `resolve_provider()`.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings, parse_json_env
from app.models import AIGenerationLog
from app.providers import registry
from app.providers.base import BaseProvider, ProviderError, ProviderReply

settings = get_settings()

# 新的 Provider 已自带默认；这张表保留给旧代码/测试引用
PROVIDER_PRESETS: dict[str, tuple[str, str]] = registry.ENV_PRESETS

DEFAULT_TASK_CONFIG: dict[str, dict] = {
    "title": {"max_tokens": 80, "temperature": 0.4},
    "post": {"max_tokens": 1600, "temperature": 0.7},
    "explain": {"max_tokens": 800, "temperature": 0.5},
    "debate": {"max_tokens": 1100, "temperature": 0.8},
    "eval": {"max_tokens": 400, "temperature": 0.1},
}

DEFAULT_PRICES: dict[str, dict] = {
    "gpt-4o-mini": {"in": 0.15, "out": 0.60},
    "gpt-4.1-mini": {"in": 0.40, "out": 1.00},
    "deepseek-chat": {"in": 0.27, "out": 1.10},
    "qwen-plus": {"in": 0.40, "out": 1.20},
    "default": {"in": 0.50, "out": 1.50},
    "@cf/meta/llama-3.1-8b-instruct": {"in": 0.0, "out": 0.0},
    # Groq 公开单价（USD / 百万 token）
    "openai/gpt-oss-20b": {"in": 0.17, "out": 0.36},
    "openai/gpt-oss-120b": {"in": 0.33, "out": 0.71},
    "qwen/qwen3.8-27b": {"in": 0.80, "out": 4.00},
}


@dataclass
class AIResult:
    task: str
    text: str
    provider: str
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: int = 0
    cost_usd: float = 0.0
    success: bool = False
    error: str = ""


def estimate_tokens(text: str) -> int:
    """Cheap cross-language estimate; good enough for budgets and logs."""
    return max(1, len(text) // 3)


def parse_json_object(text: str) -> dict:
    """Parse a JSON object from model output, tolerating code fences and chatter."""
    raw = (text or "").strip()
    if raw.startswith("```"):
        lines = raw.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        raw = "\n".join(lines).strip()
    try:
        data = json.loads(raw, strict=False)
    except json.JSONDecodeError:
        start = raw.find("{")
        end = raw.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError("模型没有返回 JSON 对象") from None
        data = json.loads(raw[start : end + 1], strict=False)
    if not isinstance(data, dict):
        raise ValueError("模型返回的 JSON 不是对象")
    return data


TRUNCATION_NOTE = "…（这段内容过长，已截断）"


def trim_messages(
    messages: list[dict],
    *,
    budget_tokens: int | None = None,
    max_chars: int | None = None,
) -> tuple[list[dict], bool]:
    """Keep prompts inside a hard budget so upstream never rejects or stalls.

    Order: cap each message, keep system + the newest turns, drop the oldest
    non-system messages until the estimate fits.
    """
    budget = max(64, int(budget_tokens or settings.ai_prompt_budget_tokens))
    limit_chars = max(200, int(max_chars or settings.ai_message_max_chars))
    changed = False

    cleaned: list[dict] = []
    for message in messages:
        role = str(message.get("role") or "user")
        content = message.get("content")
        text = content if isinstance(content, str) else str(content or "")
        cap = 2000 if role == "system" else limit_chars
        if len(text) > cap:
            text = text[: cap - len(TRUNCATION_NOTE)] + TRUNCATION_NOTE
            changed = True
        cleaned.append({"role": role, "content": text})

    system = [m for m in cleaned if m["role"] == "system"][:1]
    dialogue = [m for m in cleaned if m["role"] != "system"]
    if not dialogue:
        dialogue = [{"role": "user", "content": "继续"}]

    total = sum(estimate_tokens(m["content"]) for m in system + dialogue)
    while total > budget and len(dialogue) > 1:
        removed = dialogue.pop(0)
        total -= estimate_tokens(removed["content"])
        changed = True

    # 单条仍然超预算：直接压缩到预算内
    for item in dialogue:
        while estimate_tokens(item["content"]) > budget and len(item["content"]) > 40:
            item["content"] = item["content"][: max(40, len(item["content"]) * 3 // 4)] + TRUNCATION_NOTE
            changed = True
        total = sum(estimate_tokens(m["content"]) for m in system + dialogue)
        if total <= budget:
            break

    return system + dialogue, changed


def resolve_provider() -> BaseProvider:
    """Local user config wins; env config second; offline otherwise."""
    return registry.active()


def task_config(task: str) -> dict:
    base = dict(DEFAULT_TASK_CONFIG.get(task, DEFAULT_TASK_CONFIG["post"]))
    overrides = parse_json_env(settings.ai_task_models, {})
    task_override = overrides.get(task, {})
    if isinstance(task_override, dict):
        base.update(task_override)
    elif isinstance(task_override, str):
        base["model"] = task_override
    return base


def price_for(model: str) -> dict:
    # Cloudflare Workers AI 走账号内免费额度，不计每 token 美元成本，避免误触每日预算上限。
    if model.startswith("@cf/"):
        return {"in": 0.0, "out": 0.0}
    prices = {**DEFAULT_PRICES, **parse_json_env(settings.ai_prices, {})}
    return prices.get(model, prices["default"])


def estimate_cost(model: str, tokens_in: int, tokens_out: int) -> float:
    price = price_for(model)
    return round((tokens_in / 1_000_000) * price.get("in", 0) + (tokens_out / 1_000_000) * price.get("out", 0), 8)


def daily_cost(db: Session) -> float:
    """Global daily spend. On PostgreSQL, read with an admin-scoped session so
    per-user RLS does not hide other users' spend from the budget check."""
    if settings.is_sqlite:
        total = db.scalar(
            select(func.coalesce(func.sum(AIGenerationLog.cost_usd), 0.0)).where(
                func.date(AIGenerationLog.created_at) == date.today().isoformat()
            )
        )
        return float(total or 0.0)

    from app.database import SessionLocal
    from app.rls import set_admin_context

    with SessionLocal() as admin_db:
        set_admin_context(admin_db)
        total = admin_db.scalar(
            select(func.coalesce(func.sum(AIGenerationLog.cost_usd), 0.0)).where(
                func.date(AIGenerationLog.created_at) == date.today().isoformat()
            )
        )
    return float(total or 0.0)


def budget_exceeded(db: Session) -> bool:
    return settings.ai_daily_budget_usd > 0 and daily_cost(db) >= settings.ai_daily_budget_usd


def log_result(
    db: Session,
    result: AIResult,
    *,
    user_id: str | None = None,
    prompt_key: str = "",
    prompt_version: str = "",
) -> None:
    db.add(
        AIGenerationLog(
            user_id=user_id,
            task=result.task,
            provider=result.provider,
            model=result.model,
            prompt_key=prompt_key,
            prompt_version=prompt_version,
            tokens_in=result.tokens_in,
            tokens_out=result.tokens_out,
            latency_ms=result.latency_ms,
            cost_usd=result.cost_usd,
            success=result.success,
            error=result.error[:2000],
        )
    )


def _offline_result(task: str, provider: BaseProvider) -> AIResult:
    return AIResult(
        task=task,
        text="",
        provider="offline-engine",
        model="offline-rules",
        success=False,
        error=provider.note or "offline",
    )


def offline_result(task: str, text: str, *, tokens_in: int = 0, prompt_key: str = "") -> AIResult:
    """Rule-engine output: counts as success, costs nothing."""
    return AIResult(
        task=task,
        text=text,
        provider="offline-engine",
        model="offline-rules",
        tokens_in=tokens_in,
        tokens_out=estimate_tokens(text),
        latency_ms=0,
        cost_usd=0.0,
        success=True,
    )


async def chat(
    task: str,
    messages: list[dict],
    *,
    json_mode: bool = False,
    user_id: str | None = None,
) -> AIResult:
    """One-shot generation. Provider retries/variants live in the provider."""
    provider = resolve_provider()
    if provider.offline:
        return _offline_result(task, provider)

    cfg = task_config(task)
    start = time.perf_counter()
    safe_messages, trimmed = trim_messages(messages)
    if trimmed:
        messages = safe_messages
    try:
        reply = await provider.chat(
            messages,
            max_tokens=int(cfg.get("max_tokens", 800)),
            temperature=float(cfg.get("temperature", 0.7)),
            json_mode=json_mode,
        )
    except ProviderError as exc:
        return AIResult(
            task=task,
            text="",
            provider=provider.name,
            model=provider.model,
            latency_ms=int((time.perf_counter() - start) * 1000),
            success=False,
            error=f"{exc.kind}: {exc.message}"[:500],
        )
    except Exception as exc:  # provider bugs must degrade, not crash a request
        return AIResult(
            task=task,
            text="",
            provider=provider.name,
            model=provider.model,
            latency_ms=int((time.perf_counter() - start) * 1000),
            success=False,
            error=f"provider error: {type(exc).__name__}"[:500],
        )

    return AIResult(
        task=task,
        text=reply.text,
        provider=provider.name,
        model=reply.model or provider.model,
        tokens_in=reply.tokens_in or estimate_tokens(str(messages)),
        tokens_out=reply.tokens_out or estimate_tokens(reply.text),
        latency_ms=reply.latency_ms or int((time.perf_counter() - start) * 1000),
        cost_usd=estimate_cost(reply.model or provider.model, reply.tokens_in, reply.tokens_out),
        success=True,
    )


async def stream_chat(task: str, messages: list[dict]):
    """Yield text deltas; offline providers simply yield nothing."""
    provider = resolve_provider()
    if provider.offline:
        return
    cfg = task_config(task)
    safe_messages, trimmed = trim_messages(messages)
    if trimmed:
        messages = safe_messages
    try:
        async for delta in provider.stream(
            messages,
            max_tokens=int(cfg.get("max_tokens", 800)),
            temperature=float(cfg.get("temperature", 0.7)),
        ):
            yield delta
    except ProviderError:
        return


async def probe(provider: BaseProvider | None = None) -> dict:
    """One tiny request to check the user's own key actually works."""
    provider = provider or resolve_provider()
    if provider.offline:
        return {"ok": False, "error_kind": "offline", "error": provider.note or "离线模式", "latency_ms": 0}
    try:
        return await provider.probe()
    except ProviderError as exc:
        result = exc.as_dict()
        result["latency_ms"] = 0
        return result
    except Exception as exc:  # never leak a raw traceback to the client
        return {"ok": False, "error_kind": "unknown", "error": f"{type(exc).__name__}", "latency_ms": 0}
