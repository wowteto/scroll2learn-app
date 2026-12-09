"""Local, user-owned provider configuration (bring your own key).

The repository ships with no credentials. A user manages one or more providers on
their own machine and the keys are stored only in ``backend/local_config.json``
(git-ignored). Nothing here is ever returned in clear text.
"""

from __future__ import annotations

import json
import os
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from app.config import get_settings

settings = get_settings()
DEFAULT_FILENAME = "local_config.json"
KINDS = {"openai", "anthropic", "ollama", "offline"}
DEFAULT_BASE_URL = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com",
    "ollama": "http://127.0.0.1:11434",
    "offline": "",
}
KIND_LABELS = {
    "openai": "OpenAI 兼容",
    "anthropic": "Anthropic",
    "ollama": "Ollama",
    "offline": "离线",
}
BLOCKED_HOSTS = {"169.254.169.254", "metadata.google.internal"}
_LOCK = threading.Lock()


class ConfigError(ValueError):
    """Invalid user input for a provider entry."""


def config_path() -> Path:
    raw = (settings.local_config_path or DEFAULT_FILENAME).strip()
    path = Path(raw)
    if not path.is_absolute():
        root = Path(__file__).resolve().parent.parent
        path = root / path
    if path.is_dir():
        raise ConfigError("local_config_path 指向了一个目录")
    return path


def _read_state() -> tuple[dict, bool]:
    """Return (state, broken). broken=True means the file exists but cannot be parsed."""
    path = config_path()
    if not path.exists():
        return {}, False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}, True
    if not isinstance(data, dict):
        return {}, True
    return data, False


def _write_state(state: dict) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    payload = json.dumps(state, ensure_ascii=False, indent=2) + "\n"
    with _LOCK:
        tmp.write_text(payload, encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, path)


def validate_base_url(url: str) -> str:
    value = (url or "").strip().rstrip("/")
    if not value:
        raise ConfigError("需要 Base URL")
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"}:
        raise ConfigError("Base URL 只支持 http/https")
    if parsed.username or parsed.password:
        raise ConfigError("Base URL 不能包含用户名或密码")
    host = (parsed.hostname or "").lower()
    if not host:
        raise ConfigError("Base URL 缺少主机名")
    if host in BLOCKED_HOSTS or host.startswith("169.254."):
        raise ConfigError("Base URL 不能指向链路本地/云元数据地址")
    return value


def key_hint(key: str) -> str:
    cleaned = (key or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 6:
        return "已设置"
    return "…" + cleaned[-4:]


def _migrate(data: dict) -> dict:
    """旧版单 Provider 配置（{"ai": {...}}）升级为多 Provider。"""
    if data.get("providers") is not None or "ai" not in data:
        return data
    legacy = data.get("ai") or {}
    if not isinstance(legacy, dict) or not legacy.get("provider"):
        return {}
    name = str(legacy.get("provider") or "").lower()
    kind = "offline" if name in {"offline", "none"} else "openai"
    entry = {
        "id": "p_" + secrets.token_hex(6),
        "kind": kind,
        "label": name,
        "base_url": str(legacy.get("base_url") or DEFAULT_BASE_URL.get(kind, "")),
        "api_key": str(legacy.get("api_key") or ""),
        "model": str(legacy.get("model") or ""),
        "models": [],
        "timeout_seconds": 45,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    return {
        "version": 2,
        "active_provider_id": entry["id"],
        "providers": [entry],
    }


def load_state() -> dict:
    data, broken = _read_state()
    if broken:
        return {}
    migrated = _migrate(data)
    if migrated and migrated.get("providers") and not data.get("version"):
        try:
            _write_state(migrated)
        except OSError:
            pass
    return migrated


def is_broken() -> bool:
    return _read_state()[1]


def providers(state: dict | None = None) -> list[dict]:
    data = state if state is not None else load_state()
    entries = data.get("providers") or []
    return [entry for entry in entries if isinstance(entry, dict) and entry.get("kind") in KINDS]


def find(provider_id: str) -> dict | None:
    return next((entry for entry in providers() if entry.get("id") == provider_id), None)


def active_entry() -> dict | None:
    state = load_state()
    active_id = str(state.get("active_provider_id") or "")
    entry = next((item for item in providers(state) if item.get("id") == active_id), None)
    if entry is not None:
        return entry
    remaining = providers(state)
    return remaining[0] if remaining else None


def public_entry(entry: dict) -> dict:
    key = str(entry.get("api_key") or "")
    return {
        "id": str(entry.get("id") or ""),
        "kind": str(entry.get("kind") or ""),
        "kind_label": KIND_LABELS.get(str(entry.get("kind") or ""), ""),
        "label": str(entry.get("label") or ""),
        "base_url": str(entry.get("base_url") or ""),
        "model": str(entry.get("model") or ""),
        "models": [str(item) for item in (entry.get("models") or [])][:50],
        "timeout_seconds": float(entry.get("timeout_seconds") or 45),
        "key_set": bool(key),
        "key_hint": key_hint(key),
        "created_at": str(entry.get("created_at") or ""),
        "updated_at": str(entry.get("updated_at") or ""),
    }


def public_view() -> dict:
    state = load_state()
    entries = providers(state)
    active = active_entry()
    return {
        "configured": bool(entries),
        "broken": is_broken(),
        "providers": [public_entry(item) for item in entries],
        "active_provider_id": str((active or {}).get("id") or ""),
        "active_model": str((active or {}).get("model") or ""),
        "path": config_path().name,
    }


def _new_entry(
    *,
    kind: str,
    label: str,
    base_url: str,
    api_key: str,
    model: str,
    timeout_seconds: float,
    models: list[str] | None,
) -> dict:
    if kind not in KINDS:
        raise ConfigError(f"未知的 Provider 类型：{kind}")
    if kind == "offline":
        base_url_value, model_value = "", ""
    else:
        base_url_value = validate_base_url(base_url or DEFAULT_BASE_URL[kind])
        if kind != "ollama" and not api_key:
            raise ConfigError("这个 Provider 需要 API Key")
    timeout = max(5.0, min(180.0, float(timeout_seconds or 45)))
    return {
        "id": "p_" + secrets.token_hex(6),
        "kind": kind,
        "label": (label or "").strip()[:60],
        "base_url": base_url_value,
        "api_key": api_key,
        "model": model.strip()[:120],
        "models": [str(item)[:120] for item in (models or [])][:50],
        "timeout_seconds": timeout,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def add_provider(
    *,
    kind: str,
    label: str = "",
    base_url: str = "",
    api_key: str = "",
    model: str = "",
    timeout_seconds: float = 45,
    models: list[str] | None = None,
    activate: bool = True,
) -> dict:
    state = load_state()
    entries = providers(state)
    entry = _new_entry(
        kind=kind,
        label=label or KIND_LABELS.get(kind, kind),
        base_url=base_url,
        api_key=api_key,
        model=model,
        timeout_seconds=timeout_seconds,
        models=models,
    )
    entries.append(entry)
    state["version"] = 2
    state["providers"] = entries
    if activate or not state.get("active_provider_id"):
        state["active_provider_id"] = entry["id"]
    _write_state(state)
    return entry


def update_provider(
    provider_id: str,
    *,
    label: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    timeout_seconds: float | None = None,
    models: list[str] | None = None,
) -> dict:
    state = load_state()
    entries = providers(state)
    target = next((item for item in entries if item.get("id") == provider_id), None)
    if target is None:
        raise ConfigError("Provider 不存在")

    if base_url is not None and target.get("kind") != "offline":
        target["base_url"] = validate_base_url(base_url or DEFAULT_BASE_URL[target["kind"]])
    if label is not None:
        target["label"] = label.strip()[:60]
    if api_key is not None and api_key.strip():
        target["api_key"] = api_key.strip()
    if model is not None:
        target["model"] = model.strip()[:120]
    if timeout_seconds is not None:
        target["timeout_seconds"] = max(5.0, min(180.0, float(timeout_seconds)))
    if models is not None:
        target["models"] = [str(item)[:120] for item in models][:50]
    target["updated_at"] = datetime.now(timezone.utc).isoformat()
    state["providers"] = entries
    _write_state(state)
    return target


def delete_provider(provider_id: str) -> None:
    state = load_state()
    entries = [item for item in providers(state) if item.get("id") != provider_id]
    state["providers"] = entries
    if state.get("active_provider_id") == provider_id:
        state["active_provider_id"] = entries[0]["id"] if entries else ""
    _write_state(state)


def set_active(provider_id: str, model: str | None = None) -> dict:
    state = load_state()
    entries = providers(state)
    target = next((item for item in entries if item.get("id") == provider_id), None)
    if target is None:
        raise ConfigError("Provider 不存在")
    if model:
        target["model"] = model.strip()[:120]
        target["updated_at"] = datetime.now(timezone.utc).isoformat()
    state["active_provider_id"] = provider_id
    state["providers"] = entries
    _write_state(state)
    return target


def clear_all() -> None:
    path = config_path()
    if path.exists():
        try:
            path.unlink()
        except OSError:
            pass


def raw_api_key(entry: dict | None) -> str:
    return str((entry or {}).get("api_key") or "")


def as_any(value: Any) -> Any:  # pragma: no cover - tiny typing helper
    return value
