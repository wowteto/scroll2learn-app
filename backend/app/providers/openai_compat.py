"""OpenAI-compatible chat provider.

Covers OpenAI, Groq, DeepSeek, DashScope, Cloudflare Workers AI, OpenRouter and any
self-hosted gateway that implements `/chat/completions`.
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

RETRYABLE = {"rate_limit", "server", "timeout", "network", "unknown"}


class OpenAICompatProvider(BaseProvider):
    kind = "openai"
    default_base_url = "https://api.openai.com/v1"
    default_model = "gpt-4o-mini"
    needs_key = True

    def headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "ShuaXue/1.0",
        }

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
            "temperature": float(temperature),
            "max_tokens": int(max_tokens),
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        if stream:
            body["stream"] = True
        if body["model"].startswith("openai/gpt-oss-") and settings.ai_reasoning_effort:
            body["reasoning_effort"] = settings.ai_reasoning_effort
        if "deepseek" in body["model"].lower():
            # 推理模型把 token 花在 reasoning 上会导致正文被截断
            body["reasoning_effort"] = "none"
        # Cloudflare 的 Qwen 默认开 thinking，正文可能为空；只有它接受这个字段。
        if "api.cloudflare.com" in self.base_url and "qwen" in body["model"].lower():
            body["chat_template_kwargs"] = {"enable_thinking": False}
        return body

    def endpoint(self, path: str) -> str:
        return f"{self.base_url}{path}"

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
        body = self.payload(messages, max_tokens=max_tokens, temperature=temperature, json_mode=json_mode)
        variants = [body]
        if json_mode:
            variants.append({k: v for k, v in body.items() if k != "response_format"})

        attempts = max(settings.ai_max_retries + 1, len(variants))
        last: ProviderError | None = None
        start = time.perf_counter()

        for attempt in range(max(attempts, 4)):
            payload = variants[min(attempt, len(variants) - 1)]
            try:
                async with self.client() as client:
                    response = await client.post(
                        self.endpoint("/chat/completions"), headers=self.headers(), json=payload
                    )
            except httpx.HTTPError as exc:
                last = self.wrap_transport(exc)
                await asyncio.sleep(0.4 * (attempt + 1))
                continue

            if response.status_code >= 400:
                # 有些服务不支持 response_format / reasoning_effort：去掉再试一次。
                if response.status_code in (400, 422):
                    stripped = dict(payload)
                    changed = False
                    if "response_format" in stripped:
                        stripped.pop("response_format")
                        changed = True
                    if "reasoning_effort" in stripped:
                        stripped.pop("reasoning_effort")
                        changed = True
                    if changed:
                        payload = stripped
                        variants.append(stripped)
                        last = ProviderError("bad_request", self.error_message(response), response.status_code)
                        continue
                last = ProviderError(
                    classify_status(response.status_code),
                    self.error_message(response),
                    response.status_code,
                )
                if last.kind in RETRYABLE:
                    await asyncio.sleep(0.4 * (attempt + 1))
                continue

            data = response.json()
            choices = data.get("choices") or [{}]
            message = choices[0].get("message") or {}
            text = (message.get("content") or "").strip()
            if not text:
                finish = str(choices[0].get("finish_reason") or "")
                last = ProviderError("empty", f"模型返回空内容（finish_reason={finish}）")
                if finish == "length":
                    # 推理模型把 token 用在 reasoning 上：加大预算再试
                    bigger = min(4096, int(payload.get("max_tokens", 800)) * 2)
                    if bigger > int(payload.get("max_tokens", 800)):
                        payload = {**payload, "max_tokens": bigger}
                        variants.append(payload)
                        attempts = max(attempts, attempt + 2)
                        continue
                if "response_format" in payload:
                    payload = {k: v for k, v in payload.items() if k != "response_format"}
                    variants.append(payload)
                    attempts = max(attempts, attempt + 2)
                await asyncio.sleep(0.2)
                continue

            usage = data.get("usage") or {}
            return ProviderReply(
                text=text,
                model=str(payload.get("model") or self.model),
                tokens_in=int(usage.get("prompt_tokens") or 0),
                tokens_out=int(usage.get("completion_tokens") or 0),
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
        payload = self.payload(messages, max_tokens=max_tokens, temperature=temperature, json_mode=False, stream=True)
        async with self.client() as client:
            try:
                async with client.stream(
                    "POST", self.endpoint("/chat/completions"), headers=self.headers(), json=payload
                ) as response:
                    if response.status_code >= 400:
                        body = await response.aread()
                        raise ProviderError(
                            "unknown" if response.status_code >= 500 else "bad_request",
                            self.redact(body.decode("utf-8", "ignore")),
                            response.status_code,
                        )
                    async for line in response.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        chunk = line[5:].strip()
                        if chunk == "[DONE]":
                            break
                        try:
                            data = json.loads(chunk)
                        except ValueError:
                            continue
                        delta = ((data.get("choices") or [{}])[0].get("delta") or {}).get("content")
                        if delta:
                            yield delta
            except httpx.HTTPError as exc:
                raise self.wrap_transport(exc) from exc

    async def probe(self) -> dict:
        start = time.perf_counter()
        try:
            reply = await self.chat(
                [{"role": "user", "content": "只回复 OK"}],
                max_tokens=24,
                temperature=0.0,
            )
        except ProviderError as exc:
            return exc.as_dict()
        return {
            "ok": True,
            "status": 200,
            "latency_ms": reply.latency_ms or now_ms(start),
            "model": reply.model,
            "reply": reply.text[:40],
        }
