"""Offline provider: no network, no cost. Used when nothing is configured."""

from __future__ import annotations

from typing import AsyncIterator

from app.providers.base import BaseProvider, ProviderError, ProviderReply


class OfflineProvider(BaseProvider):
    kind = "offline"
    default_base_url = ""
    default_model = "offline-rules"
    needs_key = False
    offline = True
    label = "离线引擎"

    def __init__(self, note: str = "", entry: dict | None = None) -> None:
        super().__init__(entry or {})
        self.note = note or "没有可用的 AI Provider"
        if not self.label:
            self.label = "offline-engine"

    @property
    def model(self) -> str:  # type: ignore[override]
        return "offline-rules"

    @model.setter
    def model(self, value: str) -> None:  # 兼容 BaseProvider.__init__
        pass

    async def chat(self, messages, *, max_tokens: int, temperature: float, json_mode: bool = False) -> ProviderReply:
        raise ProviderError("unknown", self.note)

    async def stream(self, messages, *, max_tokens: int, temperature: float) -> AsyncIterator[str]:
        raise ProviderError("unknown", self.note)
        yield ""  # type: ignore[unreachable]

    async def probe(self) -> dict:
        return {"ok": False, "error_kind": "offline", "error": self.note, "latency_ms": 0}
