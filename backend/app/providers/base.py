"""Provider abstraction shared by every AI backend.

Every provider speaks the same three operations: one-shot chat, streaming chat,
and a one-request connectivity probe. Keys stay on the server; error messages are
sanitized before they reach a client or a log line.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import AsyncIterator

import httpx

KIND_LABELS = {
    "openai": "OpenAI 兼容",
    "anthropic": "Anthropic",
    "ollama": "Ollama",
    "offline": "离线",
}

ERROR_KINDS = (
    "auth",
    "rate_limit",
    "timeout",
    "network",
    "model_not_found",
    "bad_request",
    "server",
    "empty",
    "unknown",
)


class ProviderError(Exception):
    """Normalized error; `message` never contains the API key."""

    def __init__(self, kind: str, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.kind = kind if kind in ERROR_KINDS else "unknown"
        self.message = message
        self.status = status

    def as_dict(self) -> dict:
        return {"ok": False, "error_kind": self.kind, "error": self.message, "status": self.status}


@dataclass
class ProviderReply:
    text: str
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: int = 0


def classify_status(status: int) -> str:
    if status in (401, 403):
        return "auth"
    if status == 429:
        return "rate_limit"
    if status == 404:
        return "model_not_found"
    if status in (400, 422):
        return "bad_request"
    if status >= 500:
        return "server"
    return "unknown"


class BaseProvider:
    kind: str = "openai"
    default_base_url: str = ""
    default_model: str = ""
    needs_key: bool = True
    supports_stream: bool = True
    offline: bool = False
    note: str = ""

    def __init__(self, entry: dict | None = None) -> None:
        entry = entry or {}
        self.id = str(entry.get("id") or "")
        self.label = str(entry.get("label") or "")
        self.base_url = str(entry.get("base_url") or self.default_base_url).rstrip("/")
        self.api_key = str(entry.get("api_key") or "")
        self.model = str(entry.get("model") or "")
        self.timeout = float(entry.get("timeout_seconds") or 45)
        # 测试时可以替换成 httpx.MockTransport
        self.transport: httpx.AsyncBaseTransport | None = None

    @property
    def name(self) -> str:
        return self.label or self.kind

    @property
    def display(self) -> str:
        return f"{KIND_LABELS.get(self.kind, self.kind)} · {self.name}"

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=self.timeout, transport=self.transport)

    def redact(self, text: str) -> str:
        cleaned = (text or "").replace("\n", " ").strip()
        if self.api_key and self.api_key in cleaned:
            cleaned = cleaned.replace(self.api_key, "[REDACTED]")
        return cleaned[:180]

    def error_message(self, response: httpx.Response) -> str:
        try:
            data = response.json()
        except ValueError:
            return self.redact(response.text)
        if isinstance(data, dict):
            error = data.get("error")
            if isinstance(error, dict) and error.get("message"):
                return self.redact(str(error["message"]))
            if isinstance(error, str):
                return self.redact(error)
            if data.get("message"):
                return self.redact(str(data["message"]))
            if isinstance(data.get("detail"), str):
                return self.redact(data["detail"])
        return self.redact(response.text)

    def raise_for_status(self, response: httpx.Response) -> None:
        if response.status_code < 400:
            return
        raise ProviderError(
            classify_status(response.status_code),
            self.error_message(response),
            response.status_code,
        )

    def wrap_transport(self, exc: httpx.HTTPError) -> ProviderError:
        if isinstance(exc, httpx.TimeoutException):
            return ProviderError("timeout", f"请求超时（{int(self.timeout)}s）")
        if isinstance(exc, httpx.ConnectError):
            return ProviderError("network", "连不上这个服务，检查 Base URL 和网络")
        return ProviderError("network", self.redact(f"{type(exc).__name__}: {exc}"))

    async def chat(
        self,
        messages: list[dict],
        *,
        max_tokens: int,
        temperature: float,
        json_mode: bool = False,
    ) -> ProviderReply:  # pragma: no cover - implemented per provider
        raise NotImplementedError

    async def stream(
        self,
        messages: list[dict],
        *,
        max_tokens: int,
        temperature: float,
    ) -> AsyncIterator[str]:  # pragma: no cover - implemented per provider
        raise NotImplementedError
        yield ""  # type: ignore[unreachable]

    async def probe(self) -> dict:  # pragma: no cover - implemented per provider
        raise NotImplementedError


def now_ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)
