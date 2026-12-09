"""Replaceable web search adapter for grounding.

Default `wikipedia` needs no API key. Commercial providers are optional and
only read keys from backend environment variables.
"""

from __future__ import annotations

import asyncio
import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from urllib.parse import quote

import httpx

from app.config import get_settings

settings = get_settings()
TIMEOUT = 15.0


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str
    provider: str

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "url": self.url,
            "snippet": self.snippet,
            "provider": self.provider,
        }


def _clean_snippet(value: str) -> str:
    text = re.sub(r"<[^>]+>", "", value or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()[:500]


async def _wikipedia(query: str, limit: int) -> list[SearchResult]:
    params = {
        "action": "query",
        "list": "search",
        "srsearch": query,
        "srlimit": max(1, min(limit, 10)),
        "format": "json",
        "utf8": 1,
    }
    url = "https://zh.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)

    def fetch() -> dict:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "ShuaXue/1.0 (local educational app)",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise ValueError(f"维基检索被网络策略拦截（HTTP {exc.code}）；可配置 Tavily/Brave/Serper") from exc
        except urllib.error.URLError as exc:
            raise ValueError(f"维基检索网络失败：{exc.reason}") from exc

    data = await asyncio.to_thread(fetch)
    rows = data.get("query", {}).get("search", [])
    return [
        SearchResult(
            title=str(row.get("title", "")),
            url="https://zh.wikipedia.org/wiki/" + quote(str(row.get("title", ""))),
            snippet=_clean_snippet(str(row.get("snippet", ""))),
            provider="wikipedia",
        )
        for row in rows
        if row.get("title")
    ]


async def _tavily(query: str, limit: int) -> list[SearchResult]:
    if not settings.search_api_key:
        raise ValueError("SEARCH_PROVIDER=tavily 但未配置 SEARCH_API_KEY")
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        response = await client.post(
            "https://api.tavily.com/search",
            json={"api_key": settings.search_api_key, "query": query, "max_results": limit, "include_answer": False},
        )
        response.raise_for_status()
        data = response.json()
    return [
        SearchResult(
            title=str(item.get("title", "")),
            url=str(item.get("url", "")),
            snippet=_clean_snippet(str(item.get("content", ""))),
            provider="tavily",
        )
        for item in data.get("results", [])
    ]


async def _brave(query: str, limit: int) -> list[SearchResult]:
    if not settings.search_api_key:
        raise ValueError("SEARCH_PROVIDER=brave 但未配置 SEARCH_API_KEY")
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        response = await client.get(
            "https://api.search.brave.com/res/v1/web/search",
            headers={"X-Subscription-Token": settings.search_api_key, "Accept": "application/json"},
            params={"q": query, "count": limit},
        )
        response.raise_for_status()
        data = response.json()
    return [
        SearchResult(
            title=str(item.get("title", "")),
            url=str(item.get("url", "")),
            snippet=_clean_snippet(str(item.get("description", ""))),
            provider="brave",
        )
        for item in data.get("web", {}).get("results", [])
    ]


async def _serper(query: str, limit: int) -> list[SearchResult]:
    if not settings.search_api_key:
        raise ValueError("SEARCH_PROVIDER=serper 但未配置 SEARCH_API_KEY")
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        response = await client.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": settings.search_api_key, "Content-Type": "application/json"},
            json={"q": query, "num": limit},
        )
        response.raise_for_status()
        data = response.json()
    return [
        SearchResult(
            title=str(item.get("title", "")),
            url=str(item.get("link", "")),
            snippet=_clean_snippet(str(item.get("snippet", ""))),
            provider="serper",
        )
        for item in data.get("organic", [])
    ]


async def _tinyfish(query: str, limit: int) -> list[SearchResult]:
    key = settings.tinyfish_api_key or settings.search_api_key
    if not key:
        raise ValueError("SEARCH_PROVIDER=tinyfish 但未配置 TINYFISH_API_KEY")
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        response = await client.get(
            "https://api.search.tinyfish.ai",
            headers={"X-API-Key": key, "Accept": "application/json"},
            params={
                "query": query,
                "language": "zh",
                "purpose": "为中文学习平台检索可核查的来源",
            },
        )
        response.raise_for_status()
        data = response.json()
    return [
        SearchResult(
            title=str(item.get("title", "")),
            url=str(item.get("url", "")),
            snippet=_clean_snippet(str(item.get("snippet", ""))),
            provider="tinyfish",
        )
        for item in data.get("results", [])
    ]


async def search_web(query: str, limit: int = 5) -> list[SearchResult]:
    query = query.strip()
    if not query:
        return []
    provider = settings.search_provider.strip().lower()
    if provider in {"none", "off"}:
        return []
    limit = max(1, min(limit, 10))
    if provider == "wikipedia":
        return await _wikipedia(query, limit)
    if provider == "tinyfish":
        return (await _tinyfish(query, limit))[:limit]
    if provider == "tavily":
        return (await _tavily(query, limit))[:limit]
    if provider == "brave":
        return (await _brave(query, limit))[:limit]
    if provider == "serper":
        return (await _serper(query, limit))[:limit]
    raise ValueError(f"未知 SEARCH_PROVIDER: {provider}")


def filter_grounded_urls(candidate_urls: list[str], results: list[SearchResult]) -> list[str]:
    """Only keep source URLs that actually came from the search response."""
    allowed = {item.url for item in results}
    return [url for url in candidate_urls if url in allowed]
