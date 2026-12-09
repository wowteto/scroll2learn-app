"""Ollama provider: local (or self-hosted) models over `/api/chat`.

No key is required for a stock Ollama; the key field is only used when the endpoint
sits behind a reverse proxy that asks for a bearer token.
"""

from __future__ import annotations

import asyncio
import json
import time
from typing import AsyncIterator

import httpx

from app.config import get_settings
from app.providers.base import BaseProvider, ProviderError, ProviderReply, classify_status, now_ms

settings = get_settings()


class OllamaProvider(BaseProvider):
    kind = "ollama"
    default_base_url = "http://127.0.0.1:11434"
    default_model = "llama3.2"
    needs_key = False

    def headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "User-Agent": "ShuaXue/1.0"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def endpoint(self, path: str) -> str:
        base = self.base_url[:-4] if self.base_url.endswith("/api") else self.base_url
        return f"{base}{path}"

    def payload(
        self,
        messages: list[dict],
        *,
        max_tokens: int,
        temperature: float,
        json_mode: bool,
        stream: bool = False,
    ) -> dict:
        body: dict = {
            "model": self.model or self.default_model,
            "messages": messages,
            "stream": stream,
            "options": {"temperature": float(temperature), "num_predict": int(max_tokens)},
        }
        if json_mode:
            body["format"] = "json"
        return body

    async def chat(
        self,
        messages: list[dict],
        *,
        max_tokens: int,
        temperature: float,
        json_mode: bool = False,
    ) -> ProviderReply:
        body = self.payload(messages, max_tokens=max_tokens, temperature=temperature, json_mode=json_mode)
        start = time.perf_counter()
        attempts = max(settings.ai_max_retries + 1, 1)
        last: ProviderError | None = None

        for attempt in range(attempts):
            try:
                async with self.client() as client:
                    response = await client.post(self.endpoint("/api/chat"), headers=self.headers(), json=body)
            except httpx.HTTPError as exc:
                last = self.wrap_transport(exc)
                await asyncio.sleep(0.3 * (attempt + 1))
                continue

            if response.status_code >= 400:
                last = ProviderError(
                    classify_status(response.status_code),
                    self.error_message(response),
                    response.status_code,
                )
                if last.kind in {"server", "rate_limit", "unknown"}:
                    await asyncio.sleep(0.3 * (attempt + 1))
                    continue
                raise last

            try:
                data = response.json()
            except ValueError:
                raise ProviderError("bad_request", "Ollama 返回的不是 JSON，检查 Base URL") from None
            message = data.get("message") or {}
            text = str(message.get("content") or "").strip()
            if not text:
                last = ProviderError("empty", f"模型返回空内容（done_reason={data.get('done_reason', '')}）")
                continue

            return ProviderReply(
                text=text,
                model=str(data.get("model") or self.model),
                tokens_in=int(data.get("prompt_eval_count") or 0),
                tokens_out=int(data.get("eval_count") or 0),
                latency_ms=now_ms(start),
            )

        raise last or ProviderError("unknown", "调用失败")

    async def stream(
        self,
        messages: list[dict],
        *,
        max_tokens: int,
        temperature: float,
    ) -> AsyncIterator[str]:
        body = self.payload(messages, max_tokens=max_tokens, temperature=temperature, json_mode=False, stream=True)
        async with self.client() as client:
            try:
                async with client.stream(
                    "POST", self.endpoint("/api/chat"), headers=self.headers(), json=body
                ) as response:
                    if response.status_code >= 400:
                        raw = await response.aread()
                        raise ProviderError(
                            classify_status(response.status_code),
                            self.redact(raw.decode("utf-8", "ignore")),
                            response.status_code,
                        )
                    async for line in response.aiter_lines():
                        if not line.strip():
                            continue
                        try:
                            data = json.loads(line)
                        except ValueError:
                            continue
                        delta = (data.get("message") or {}).get("content")
                        if delta:
                            yield str(delta)
                        if data.get("done"):
                            break
            except httpx.HTTPError as exc:
                raise self.wrap_transport(exc) from exc

    async def probe(self) -> dict:
        start = time.perf_counter()
        try:
            async with self.client() as client:
                tags = await client.get(self.endpoint("/api/tags"), headers=self.headers())
        except httpx.HTTPError as exc:
            result = self.wrap_transport(exc).as_dict()
            result["latency_ms"] = now_ms(start)
            return result

        if tags.status_code >= 400:
            result = ProviderError(
                classify_status(tags.status_code), self.error_message(tags), tags.status_code
            ).as_dict()
            result["latency_ms"] = now_ms(start)
            return result

        try:
            models = [str(item.get("name") or "") for item in (tags.json().get("models") or [])]
        except ValueError:
            models = []

        target = self.model or self.default_model
        if models and target not in models and f"{target}:latest" not in models:
            return {
                "ok": False,
                "error_kind": "model_not_found",
                "error": f"Ollama 里没有模型 {target}；先运行 ollama pull {target}",
                "latency_ms": now_ms(start),
                "models": models[:20],
            }

        try:
            reply = await self.chat([{"role": "user", "content": "只回复 OK"}], max_tokens=16, temperature=0.0)
        except ProviderError as exc:
            result = exc.as_dict()
            result["latency_ms"] = now_ms(start)
            result["models"] = models[:20]
            return result

        return {
            "ok": True,
            "status": 200,
            "latency_ms": reply.latency_ms or now_ms(start),
            "model": reply.model,
            "reply": reply.text[:40],
            "models": models[:20],
        }
