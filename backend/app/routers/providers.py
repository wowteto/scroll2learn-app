"""Multi-provider management (BYO keys).

All endpoints write credentials to the local machine, so they are loopback-only or
require a real admin token. Keys are never returned to the client.
"""

from __future__ import annotations

from typing import Literal

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

from app import local_settings
from app.deps import require_local_owner
from app.providers.base import KIND_LABELS, BaseProvider, ProviderError
from app.providers.registry import build
from app.services import ai

router = APIRouter(prefix="/providers", tags=["providers"])
ProviderKind = Literal["openai", "anthropic", "ollama", "offline"]


PROVIDER_CATALOG: list[dict] = [
    {"id": "openai", "label": "OpenAI", "kind": "openai", "base_url": "https://api.openai.com/v1", "default_model": "gpt-4o-mini", "docs": "https://platform.openai.com/api-keys", "note": "官方 API，按量计费"},
    {"id": "groq", "label": "Groq", "kind": "openai", "base_url": "https://api.groq.com/openai/v1", "default_model": "openai/gpt-oss-20b", "docs": "https://console.groq.com/keys", "note": "免费额度，速度快"},
    {"id": "deepseek", "label": "DeepSeek", "kind": "openai", "base_url": "https://api.deepseek.com/v1", "default_model": "deepseek-chat", "docs": "https://platform.deepseek.com/api_keys", "note": "便宜，中文好"},
    {"id": "qwen", "label": "通义千问 DashScope", "kind": "openai", "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "default_model": "qwen-plus", "docs": "https://bailian.console.aliyun.com/", "note": "阿里云百炼"},
    {"id": "moonshot", "label": "Moonshot Kimi", "kind": "openai", "base_url": "https://api.moonshot.cn/v1", "default_model": "moonshot-v1-8k", "docs": "https://platform.moonshot.cn/console/api-keys", "note": "长上下文"},
    {"id": "zhipu", "label": "智谱 GLM", "kind": "openai", "base_url": "https://open.bigmodel.cn/api/paas/v4", "default_model": "glm-4-flash", "docs": "https://open.bigmodel.cn/usercenter/apikeys", "note": "国内直连"},
    {"id": "openrouter", "label": "OpenRouter", "kind": "openai", "base_url": "https://openrouter.ai/api/v1", "default_model": "openai/gpt-4o-mini", "docs": "https://openrouter.ai/keys", "note": "聚合多家模型"},
    {"id": "together", "label": "Together", "kind": "openai", "base_url": "https://api.together.xyz/v1", "default_model": "meta-llama/Llama-3.3-70B-Instruct-Turbo", "docs": "https://api.together.ai/settings/api-keys", "note": "开源模型托管"},
    {"id": "fireworks", "label": "Fireworks", "kind": "openai", "base_url": "https://api.fireworks.ai/inference/v1", "default_model": "accounts/fireworks/models/llama-v3p1-8b-instruct", "docs": "https://fireworks.ai/account/api-keys", "note": "开源模型托管"},
    {"id": "mistral", "label": "Mistral", "kind": "openai", "base_url": "https://api.mistral.ai/v1", "default_model": "mistral-small-latest", "docs": "https://console.mistral.ai/api-keys/", "note": "欧洲厂商"},
    {"id": "xai", "label": "xAI Grok", "kind": "openai", "base_url": "https://api.x.ai/v1", "default_model": "grok-2-latest", "docs": "https://console.x.ai/", "note": "xAI 官方"},
    {"id": "cerebras", "label": "Cerebras", "kind": "openai", "base_url": "https://api.cerebras.ai/v1", "default_model": "llama3.1-8b", "docs": "https://cloud.cerebras.ai/", "note": "推理极快"},
    {"id": "siliconflow", "label": "硅基流动 SiliconFlow", "kind": "openai", "base_url": "https://api.siliconflow.cn/v1", "default_model": "Qwen/Qwen2.5-7B-Instruct", "docs": "https://cloud.siliconflow.cn/account/ak", "note": "国内聚合，有免费模型"},
    {"id": "gemini", "label": "Google Gemini（OpenAI 兼容）", "kind": "openai", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "default_model": "gemini-2.0-flash", "docs": "https://aistudio.google.com/apikey", "note": "有免费额度"},
    {"id": "anthropic", "label": "Anthropic Claude", "kind": "anthropic", "base_url": "https://api.anthropic.com", "default_model": "", "docs": "https://console.anthropic.com/settings/keys", "note": "需自填模型名"},
    {"id": "ollama", "label": "Ollama（本机）", "kind": "ollama", "base_url": "http://127.0.0.1:11434", "default_model": "llama3.2", "docs": "https://ollama.com/", "note": "不用 Key，先 ollama pull"},
    {"id": "custom", "label": "其他 OpenAI 兼容服务", "kind": "openai", "base_url": "", "default_model": "", "docs": "", "note": "自己填 Base URL（/v1 结尾）"},
]


@router.get("/catalog")
def provider_catalog(
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    require_local_owner(request, x_admin_token)
    return {"providers": PROVIDER_CATALOG}


class DiscoverIn(BaseModel):
    base_url: str | None = Field(default=None, max_length=400)
    api_key: str | None = Field(default=None, max_length=400)
    kind: Literal["openai", "ollama"] = "openai"


def _fetch_models(base_url: str, api_key: str, kind: str) -> list[str]:
    import httpx

    base = (base_url or "").rstrip("/")
    if kind == "ollama":
        url = f"{base}/api/tags"
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    else:
        url = f"{base}/models"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"} if api_key else {}
    with httpx.Client(timeout=20) as client:
        response = client.get(url, headers=headers)
        if response.status_code >= 400:
            raise ProviderError("auth" if response.status_code in (401, 403) else "bad_request", f"HTTP {response.status_code}")
        data = response.json()
    if kind == "ollama":
        return [str(item.get("name") or "") for item in (data.get("models") or []) if isinstance(item, dict)]
    return [str(item.get("id") or "") for item in (data.get("data") or []) if isinstance(item, dict)]


@router.post("/discover")
def discover_models(
    payload: DiscoverIn,
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    """输入 Base URL + Key，直接拉取该服务商的模型列表（不落盘）。"""
    require_local_owner(request, x_admin_token)
    try:
        base = local_settings.validate_base_url(payload.base_url or "http://127.0.0.1:11434")
    except local_settings.ConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    try:
        try:
            models = _fetch_models(base, (payload.api_key or "").strip(), payload.kind)
        except ProviderError:
            if payload.kind != "openai" or base.endswith("/v1") or base.endswith("/v4"):
                raise
            models = _fetch_models(base + "/v1", (payload.api_key or "").strip(), payload.kind)
            base = base + "/v1"
    except ProviderError as exc:
        return {"ok": False, "models": [], "error_kind": exc.kind, "error": exc.message}
    except Exception as exc:  # noqa: BLE001 - surface a readable message, never the key
        return {"ok": False, "models": [], "error_kind": "network", "error": type(exc).__name__}
    return {"ok": True, "models": [m for m in models if m][:200], "count": len(models)}


class ProviderIn(BaseModel):
    kind: ProviderKind
    label: str | None = Field(default=None, max_length=60)
    base_url: str | None = Field(default=None, max_length=400)
    api_key: str | None = Field(default=None, max_length=400)
    model: str | None = Field(default=None, max_length=120)
    timeout_seconds: float = Field(default=45, ge=5, le=180)
    activate: bool = True


class ProviderUpdateIn(BaseModel):
    label: str | None = Field(default=None, max_length=60)
    base_url: str | None = Field(default=None, max_length=400)
    api_key: str | None = Field(default=None, max_length=400)
    model: str | None = Field(default=None, max_length=120)
    timeout_seconds: float | None = Field(default=None, ge=5, le=180)


class ActivateIn(BaseModel):
    model: str | None = Field(default=None, max_length=120)


class OwnerTokenIn(BaseModel):
    token: str = Field(min_length=24, max_length=128)


@router.post("/owner/token")
def set_owner_token(
    payload: OwnerTokenIn,
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    from app.deps import OWNER_TOKEN_FILE, is_loopback

    if not is_loopback(request):
        raise HTTPException(status_code=403, detail="只能在运行服务的这台电脑上设置所有者令牌")
    OWNER_TOKEN_FILE.write_text(payload.token.strip(), encoding="utf-8")
    return {"ok": True, "note": "令牌已保存到本机；远程页面请填同一个令牌"}


def require_ajax(x_requested_with: str | None = Header(default=None, alias="X-Requested-With")) -> None:
    """Forces a CORS preflight on bodyless POSTs (blocks cross-site CSRF)."""
    if (x_requested_with or "").strip() != "shuaxue":
        raise HTTPException(status_code=400, detail="缺少 X-Requested-With: shuaxue")


def _effective() -> dict:
    provider = ai.resolve_provider()
    source = "local" if local_settings.providers() else ("env" if not provider.offline else "none")
    return {
        "kind": provider.kind,
        "kind_label": KIND_LABELS.get(provider.kind, provider.kind),
        "label": provider.label,
        "name": provider.name,
        "model": provider.model,
        "offline": provider.offline,
        "note": provider.note,
        "source": source,
    }


def _view() -> dict:
    return {"local": local_settings.public_view(), "effective": _effective()}


def _get(provider_id: str) -> dict:
    entry = local_settings.find(provider_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Provider 不存在")
    return entry


@router.get("")
def list_providers(
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    require_local_owner(request, x_admin_token)
    return _view()


@router.get("/kinds")
def list_kinds(
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    require_local_owner(request, x_admin_token)
    return {
        "kinds": [
            {
                "kind": "openai",
                "label": "OpenAI 兼容",
                "default_base_url": "https://api.openai.com/v1",
                "default_model": "gpt-4o-mini",
                "needs_key": True,
                "note": "OpenAI / Groq / DeepSeek / OpenRouter / 自建网关，任何支持 /chat/completions 的服务",
            },
            {
                "kind": "anthropic",
                "label": "Anthropic",
                "default_base_url": "https://api.anthropic.com",
                "default_model": "",
                "needs_key": True,
                "note": "Anthropic Messages API（/v1/messages），需要自己填模型名",
            },
            {
                "kind": "ollama",
                "label": "Ollama",
                "default_base_url": "http://127.0.0.1:11434",
                "default_model": "llama3.2",
                "needs_key": False,
                "note": "本地运行的 Ollama；不给 Key 也行，模型要先 ollama pull",
            },
            {
                "kind": "offline",
                "label": "离线",
                "default_base_url": "",
                "default_model": "",
                "needs_key": False,
                "note": "不调用任何模型，0 费用",
            },
        ]
    }


@router.post("")
def create_provider(
    payload: ProviderIn,
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    require_local_owner(request, x_admin_token)
    try:
        local_settings.add_provider(
            kind=payload.kind,
            label=payload.label or "",
            base_url=payload.base_url or "",
            api_key=(payload.api_key or "").strip(),
            model=payload.model or "",
            timeout_seconds=payload.timeout_seconds,
            activate=payload.activate,
        )
    except local_settings.ConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _view()


@router.put("/{provider_id}")
def update_provider(
    provider_id: str,
    payload: ProviderUpdateIn,
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    require_local_owner(request, x_admin_token)
    _get(provider_id)
    try:
        local_settings.update_provider(
            provider_id,
            label=payload.label,
            base_url=payload.base_url,
            api_key=payload.api_key,
            model=payload.model,
            timeout_seconds=payload.timeout_seconds,
        )
    except local_settings.ConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _view()


@router.delete("/{provider_id}")
def delete_provider(
    provider_id: str,
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    require_local_owner(request, x_admin_token)
    _get(provider_id)
    local_settings.delete_provider(provider_id)
    return _view()


@router.post("/{provider_id}/activate")
def activate_provider(
    provider_id: str,
    payload: ActivateIn,
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    require_local_owner(request, x_admin_token)
    _get(provider_id)
    try:
        local_settings.set_active(provider_id, payload.model)
    except local_settings.ConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _view()


@router.post("/{provider_id}/test")
async def test_provider(
    provider_id: str,
    request: Request,
    _: None = Depends(require_ajax),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    require_local_owner(request, x_admin_token)
    entry = _get(provider_id)
    provider: BaseProvider = build(entry)
    if provider.offline:
        return {"ok": False, "error_kind": "offline", "error": "这是离线 Provider", "latency_ms": 0}
    try:
        result = await provider.probe()
    except ProviderError as exc:
        result = exc.as_dict()
        result["latency_ms"] = 0
    return {**result, "provider": local_settings.public_entry(entry)["label"] or entry.get("kind")}


@router.get("/{provider_id}/models")
async def provider_models(
    provider_id: str,
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> dict:
    require_local_owner(request, x_admin_token)
    entry = _get(provider_id)
    provider = build(entry)
    if provider.offline:
        return {"models": [], "note": "离线 Provider 没有模型列表"}

    try:
        if provider.kind == "openai":
            async with provider.client() as client:
                response = await client.get(f"{provider.base_url}/models", headers=provider.headers())
            if response.status_code >= 400:
                return {"models": [], "note": "这个服务不支持模型列表，手动填模型名即可"}
            data = response.json().get("data") or []
            models = [str(item.get("id") or "") for item in data if isinstance(item, dict)]
        elif provider.kind == "ollama":
            async with provider.client() as client:
                response = await client.get(f"{provider.base_url}/api/tags")
            if response.status_code >= 400:
                return {"models": [], "note": "Ollama 没有响应 /api/tags"}
            models = [str(item.get("name") or "") for item in (response.json().get("models") or [])]
        else:
            return {"models": [], "note": "Anthropic 请在控制台确认模型名"}
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        return {"models": [], "note": f"取模型列表失败：{type(exc).__name__}"}

    models = [model for model in models if model][:100]
    if models:
        local_settings.update_provider(provider_id, models=models)
    return {"models": models}
