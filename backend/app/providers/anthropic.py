"""Anthropic Messages API provider (`/v1/messages`).

Uses Anthropic's own request/response shape (x-api-key + anthropic-version), not the
OpenAI compatibility layer, so model names and errors behave the way Anthropic
documents them.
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
ANTHROPIC_VERSION = "2023-06-01"


class AnthropicProvider(BaseProvider):
    kind = "anthropic"
    default_base_url = "https://api.anthropic.com"
    default_model = ""
    needs_key = True

    def headers(self) -> dict[str, str]:
        return {
            "x-api-key": self.api_key,
            "anthropic-version": ANTHROPIC_VERSION,
            "content-type": "application/json",
            "User-Agent": "ShuaXue/1.0",
        }

    def endpoint(self, path: str) -> str:
        return f"{self.base_url}{path}"

    @staticmethod
    def split_system(messages: list[dict]) -> tuple[str, list[dict]]:
        system_parts: list[str] = []
        rest: list[dict] = []
        for message in messages:
            role = message.get("role")
            content = message.get("content")
            text = content if isinstance(content, str) else str(content)
            if role == "system":
                system_parts.append(text)
                continue
            if role not in ("user", "assistant"):
                role = "user"
            rest.append({"role": role, "content": text})
        if not rest:
            rest = [{"role": "user", "content": "继续"}]
        # 连续同角色会被 Anthropic 拒绝，这里合并一下
        merged: list[dict] = []
        for item in rest:
            if merged and merged[-1]["role"] == item["role"]:
                merged[-1]["content"] = f"{merged[-1]['content']}\n{item['content']}"
            else:
                merged.append(item)
        return "\n\n".join(system_parts).strip(), merged

    def payload(
        self,
        messages: list[dict],
        *,
        max_tokens: int,
        temperature: float,
        json_mode: bool,
        stream: bool = False,
    ) -> dict:
        system, dialogue = self.split_system(messages)
        if json_mode:
            instruction = "只输出一个 JSON 对象，不要代码块、不要任何解释。"
            system = f"{system}\n\n{instruction}".strip()
        body: dict = {
            "model": self.model,
            "max_tokens": max(1, int(max_tokens)),
            "temperature": float(temperature),
            "messages": dialogue,
        }
        if system:
            body["system"] = system
        if stream:
            body["stream"] = True
        return body

    async def chat(
        self,
        messages: list[dict],
        *,
        max_tokens: int,
        temperature: float,
        json_mode: bool = False,
    ) -> ProviderReply:
        if not self.api_key:
            raise ProviderError("auth", "这个 Provider 需要 API Key")
        if not self.model:
            raise ProviderError("model_not_found", "还没有填写 Anthropic 模型名")
        body = self.payload(messages, max_tokens=max_tokens, temperature=temperature, json_mode=json_mode)
        start = time.perf_counter()
        attempts = max(settings.ai_max_retries + 1, 1)
        last: ProviderError | None = None

        for attempt in range(attempts):
            try:
                async with self.client() as client:
                    response = await client.post(self.endpoint("/v1/messages"), headers=self.headers(), json=body)
            except httpx.HTTPError as exc:
                last = self.wrap_transport(exc)
                await asyncio.sleep(0.4 * (attempt + 1))
                continue

            if response.status_code >= 400:
                last = ProviderError(
                    classify_status(response.status_code),
                    self.error_message(response),
                    response.status_code,
                )
                if last.kind in {"rate_limit", "server", "unknown"}:
                    await asyncio.sleep(0.4 * (attempt + 1))
                    continue
                raise last

            data = response.json()
            blocks = data.get("content") or []
            text = "".join(str(block.get("text") or "") for block in blocks if block.get("type") == "text").strip()
            if not text:
                last = ProviderError("empty", f"模型返回空内容（stop_reason={data.get('stop_reason', '')}）")
                await asyncio.sleep(0.2)
                continue

            usage = data.get("usage") or {}
            return ProviderReply(
                text=text,
                model=str(data.get("model") or self.model),
                tokens_in=int(usage.get("input_tokens") or 0),
                tokens_out=int(usage.get("output_tokens") or 0),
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
        if not self.api_key:
            raise ProviderError("auth", "这个 Provider 需要 API Key")
        body = self.payload(messages, max_tokens=max_tokens, temperature=temperature, json_mode=False, stream=True)
        async with self.client() as client:
            try:
                async with client.stream(
                    "POST", self.endpoint("/v1/messages"), headers=self.headers(), json=body
                ) as response:
                    if response.status_code >= 400:
                        raw = await response.aread()
                        raise ProviderError(
                            classify_status(response.status_code),
                            self.redact(raw.decode("utf-8", "ignore")),
                            response.status_code,
                        )
                    async for line in response.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        chunk = line[5:].strip()
                        if not chunk or chunk == "[DONE]":
                            continue
                        try:
                            event = json.loads(chunk)
                        except ValueError:
                            continue
                        if event.get("type") == "content_block_delta":
                            delta = event.get("delta") or {}
                            if delta.get("type") == "text_delta" and delta.get("text"):
                                yield str(delta["text"])
                        if event.get("type") == "message_stop":
                            break
            except httpx.HTTPError as exc:
                raise self.wrap_transport(exc) from exc

    async def probe(self) -> dict:
        start = time.perf_counter()
        try:
            reply = await self.chat(
                [{"role": "user", "content": "Reply with OK only."}],
                max_tokens=16,
                temperature=0.0,
            )
        except ProviderError as exc:
            result = exc.as_dict()
            result["latency_ms"] = now_ms(start)
            return result
        return {
            "ok": True,
            "status": 200,
            "latency_ms": reply.latency_ms or now_ms(start),
            "model": reply.model,
            "reply": reply.text[:40],
        }
