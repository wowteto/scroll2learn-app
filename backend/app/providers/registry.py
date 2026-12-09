"""Build the provider that should answer right now.

Priority: local user configuration > legacy env configuration > offline.
"""

from __future__ import annotations

from app import local_settings
from app.config import get_settings
from app.providers.anthropic import AnthropicProvider
from app.providers.base import BaseProvider
from app.providers.offline import OfflineProvider
from app.providers.ollama import OllamaProvider
from app.providers.openai_compat import OpenAICompatProvider

settings = get_settings()

CLASSES: dict[str, type[BaseProvider]] = {
    "openai": OpenAICompatProvider,
    "anthropic": AnthropicProvider,
    "ollama": OllamaProvider,
    "offline": OfflineProvider,
}

ENV_PRESETS: dict[str, tuple[str, str]] = {
    "groq": ("https://api.groq.com/openai/v1", "openai/gpt-oss-20b"),
    "openai": ("https://api.openai.com/v1", "gpt-4o-mini"),
    "deepseek": ("https://api.deepseek.com/v1", "deepseek-chat"),
    "qwen": ("https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"),
    "custom": ("", "gpt-4o-mini"),
}


def build(entry: dict) -> BaseProvider:
    cls = CLASSES.get(str(entry.get("kind") or ""), OfflineProvider)
    try:
        if cls is OfflineProvider:
            return OfflineProvider(entry=entry)
        return cls(entry)
    except (ValueError, TypeError) as exc:
        return OfflineProvider(f"Provider 配置有问题：{exc}")


def from_env() -> BaseProvider:
    """Legacy `.env` path, kept for developers who prefer env vars."""
    name = (settings.ai_provider or "").strip().lower()
    if name in {"", "offline", "none"}:
        return OfflineProvider("AI_PROVIDER=offline")

    if name in {"auto", "cloudflare"} and settings.cf_account_id and settings.cf_api_token:
        model = settings.cf_model or "@cf/meta/llama-3.1-8b-instruct"
        if not model.startswith("@cf/") and settings.ai_model.startswith("@cf/"):
            model = settings.ai_model
        return build(
            {
                "kind": "openai",
                "label": "cloudflare",
                "base_url": f"https://api.cloudflare.com/client/v4/accounts/{settings.cf_account_id}/ai/v1",
                "api_key": settings.cf_api_token,
                "model": model,
            }
        )

    if name in ENV_PRESETS and settings.ai_api_key:
        base_url, model = ENV_PRESETS[name]
        base_url = settings.ai_base_url or base_url
        if not base_url:
            return OfflineProvider("自定义 Provider 缺少 AI_BASE_URL")
        return build(
            {
                "kind": "openai",
                "label": name,
                "base_url": base_url,
                "api_key": settings.ai_api_key,
                "model": settings.ai_model or model,
                "timeout_seconds": settings.ai_timeout_seconds,
            }
        )

    if name == "anthropic" and settings.ai_api_key:
        return build(
            {
                "kind": "anthropic",
                "label": "anthropic",
                "base_url": settings.ai_base_url or "https://api.anthropic.com",
                "api_key": settings.ai_api_key,
                "model": settings.ai_model,
                "timeout_seconds": settings.ai_timeout_seconds,
            }
        )

    if name == "ollama":
        return build(
            {
                "kind": "ollama",
                "label": "ollama",
                "base_url": settings.ai_base_url or "http://127.0.0.1:11434",
                "api_key": settings.ai_api_key,
                "model": settings.ai_model or "llama3.2",
                "timeout_seconds": settings.ai_timeout_seconds,
            }
        )

    return OfflineProvider("没有可用的模型密钥（可在 /setup 导入自己的 Key）")


def active() -> BaseProvider:
    if local_settings.is_broken():
        return OfflineProvider(
            "本机 Key 文件损坏，无法读取；请在 /setup 重新导入，或删除 backend/local_config.json"
        )

    entry = local_settings.active_entry()
    if entry is not None:
        kind = str(entry.get("kind") or "")
        if kind == "offline":
            return OfflineProvider("本机设置：离线模式")
        if kind != "ollama" and not local_settings.raw_api_key(entry):
            return OfflineProvider("本机 Provider 还没有填写 API Key")
        return build(entry)

    return from_env()
