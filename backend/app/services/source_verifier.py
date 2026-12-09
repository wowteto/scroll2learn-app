"""Source health checks.

A reachable link is only a link health signal; it is never evidence that the
fact is correct. UI must keep that distinction.
"""

from __future__ import annotations

import asyncio
import ssl
import urllib.error
import urllib.request
from datetime import datetime, timezone
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PostSource

USER_AGENT = "ShuaXue-SourceCheck/1.0 (local educational app)"
TIMEOUT = 10.0
CONCURRENCY = 5


def _fetch_status(url: str) -> tuple[str, int | None, str]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            status = int(response.status)
            if 200 <= status < 400:
                return "reachable", status, ""
            if status in {401, 403, 429, 451}:
                return "blocked", status, f"站点拦截自动核验（HTTP {status}）"
            return "unreachable", status, f"HTTP {status}"
    except urllib.error.HTTPError as exc:
        status = int(exc.code)
        if status in {401, 403, 429, 451}:
            return "blocked", status, f"站点拦截自动核验（HTTP {status}）"
        return "unreachable", status, f"HTTP {status}"
    except (urllib.error.URLError, ValueError) as exc:
        reason = getattr(exc, "reason", exc)
        if isinstance(reason, ssl.SSLError) or isinstance(exc, ssl.SSLError):
            # Proxy/CA chains can break certificate verification for link
            # health checks. This only reads a status code from a public URL.
            try:
                context = ssl._create_unverified_context()  # noqa: SLF001
                with urllib.request.urlopen(request, timeout=TIMEOUT, context=context) as response:
                    status = int(response.status)
                    return ("reachable" if 200 <= status < 400 else "unreachable", status, "")
            except urllib.error.HTTPError as inner:
                code = int(inner.code)
                if code in {401, 403, 429, 451}:
                    return "blocked", code, f"站点拦截自动核验（HTTP {code}）"
                return "unreachable", code, f"HTTP {code}"
            except Exception as inner:
                return "unreachable", None, f"{type(inner).__name__}: {inner}"[:300]
        return "unreachable", None, f"{type(exc).__name__}: {reason}"[:300]


async def _check(source: PostSource, semaphore: asyncio.Semaphore):
    url = (source.url or "").strip()
    if not url:
        return source, "unverified", None, "用户教材/无链接"
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return source, "unreachable", None, "不是有效的 http(s) 链接"
    source.domain = parsed.netloc[:200]
    async with semaphore:
        status, http_status, error = await asyncio.to_thread(_fetch_status, url)
        return source, status, http_status, error


async def verify_sources(db: Session, post_id: str | None = None) -> dict:
    stmt = select(PostSource)
    if post_id:
        stmt = stmt.where(PostSource.post_id == post_id)
    sources = list(db.scalars(stmt).all())
    if not sources:
        return {"checked": 0, "reachable": 0, "blocked": 0, "unreachable": 0, "unverified": 0}

    semaphore = asyncio.Semaphore(CONCURRENCY)
    results = await asyncio.gather(*(_check(source, semaphore) for source in sources))

    now = datetime.now(timezone.utc)
    counts = {"reachable": 0, "blocked": 0, "unreachable": 0, "unverified": 0}
    for source, status, http_status, error in results:
        source.verification_status = status
        source.http_status = http_status
        source.verified_at = now if status != "unverified" else None
        source.verification_error = error
        counts[status] += 1
    db.flush()
    return {
        "checked": len(results),
        "reachable": counts["reachable"],
        "blocked": counts["blocked"],
        "unreachable": counts["unreachable"],
        "unverified": counts["unverified"],
        "checked_at": now.isoformat(),
    }
