"""Long-term social-grade memory: events, retrieval, consolidation, forget.

Design notes:
- Events are structured rows (`MemoryEvent`), not just a 6-item summary.
- Retrieval is hybrid: cosine similarity on a local hashed embedding + recency +
  weight. A real embedding provider can replace the hash later; the schema stores
  the vector so pgvector can be added without a data migration.
- Consolidation turns events into a small `UserModel` (traits + summary) and decays
  old memories so the persona behaves like an acquaintance, not a log file.
"""

from __future__ import annotations

import hashlib
import math
from datetime import datetime, timedelta, timezone

import httpx

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import MemoryEvent, PersonaMemory, Post, UserModel
from app.providers import registry

settings = get_settings()

EMBED_DIM = 128
TRAIT_KEYWORDS = {
    "类比": ("类比", "例子", "比喻", "生活"),
    "公式": ("公式", "推导", "证明", "计算"),
    "直觉": ("直觉", "为什么", "感觉", "理解"),
    "记忆": ("记忆", "复习", "忘了", "记住"),
    "考试": ("考试", "题目", "分数", "刷题"),
    "编程": ("代码", "编程", "程序", "函数"),
    "数学": ("数学", "概率", "统计", "方程"),
    "生物": ("细胞", "免疫", "基因", "生物"),
    "心理": ("心理", "情绪", "焦虑", "动机"),
    "视频": ("视频", "图", "可视化", "动画"),
}


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _stable(text: str) -> str:
    return hashlib.blake2b(text.encode("utf-8"), digest_size=16).hexdigest()


def hash_embed(text: str) -> list[float]:
    """Deterministic 128-dim hashed embedding (works offline, no API cost)."""
    vector = [0.0] * EMBED_DIM
    cleaned = " ".join((text or "").lower().split())
    if not cleaned:
        return vector
    grams = [cleaned[i : i + 2] for i in range(max(1, len(cleaned) - 1))]
    for gram in grams:
        digest = int(_stable(gram), 16)
        index = digest % EMBED_DIM
        sign = 1.0 if (digest >> 8) % 2 else -1.0
        vector[index] += sign
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [round(value / norm, 5) for value in vector]


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(float(v) * float(v) for v in vector))
    if norm == 0:
        return []
    return [round(float(v) / norm, 5) for v in vector]


def remote_embed(text: str, *, as_query: bool = False) -> tuple[list[float], str]:
    """Ask the active provider for a real embedding; empty result means unavailable."""
    model = (settings.ai_embedding_model or "").strip()
    if not model:
        return [], ""
    provider = registry.active()
    offline = provider.offline
    if (offline or provider.kind == "ollama") and "nomic" in model.lower():
        text = ("search_query: " if as_query else "search_document: ") + text
    local_kind = "ollama" if (offline or provider.kind == "ollama") else provider.kind
    ollama_base = (settings.ai_embedding_base_url or "http://127.0.0.1:11434").rstrip("/")
    try:
        timeout = min(getattr(provider, "timeout", 15.0), 15.0)
        with httpx.Client(timeout=timeout, transport=getattr(provider, "transport", None)) as client:
            if offline or provider.kind == "ollama":
                base = ollama_base[:-4] if ollama_base.endswith("/api") else ollama_base
                response = client.post(
                    f"{base}/api/embeddings",
                    headers={"Content-Type": "application/json"},
                    json={"model": model, "prompt": text},
                )
                if response.status_code >= 400:
                    return [], ""
                vector = (response.json() or {}).get("embedding") or []
            elif provider.kind == "openai":
                response = client.post(
                    f"{provider.base_url}/embeddings",
                    headers={"Authorization": f"Bearer {provider.api_key}", "Content-Type": "application/json"},
                    json={"model": model, "input": text},
                )
                if response.status_code >= 400:
                    return [], ""
                data = (response.json() or {}).get("data") or [{}]
                vector = (data[0] or {}).get("embedding") or []
            else:
                return [], ""
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return [], ""
    normalized = _normalize([float(value) for value in vector]) if vector else []
    if not normalized:
        return [], ""
    return normalized, f"{local_kind}:{model}"[:32]


def embed_text(text: str) -> list[float]:
    """Backward-compatible helper: real embedding when configured, else hash."""
    vector, _ = embed_with_model(text)
    return vector


def embed_with_model(text: str, *, as_query: bool = False) -> tuple[list[float], str]:
    vector, model = remote_embed(text, as_query=as_query)
    if vector:
        return vector, model
    return hash_embed(text), "hash128"


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    return max(-1.0, min(1.0, dot))


def _grams(text: str) -> set[str]:
    cleaned = " ".join((text or "").lower().split())
    return {cleaned[i : i + 2] for i in range(max(1, len(cleaned) - 1))}


def lexical_overlap(query: str, text: str) -> float:
    """How much of the query's character bigrams appear in the memory (0..1)."""
    a = _grams(query)
    if not a:
        return 0.0
    b = _grams(text)
    return len(a & b) / len(a)


def recency_score(created_at: datetime | None, now: datetime | None = None) -> float:
    if created_at is None:
        return 0.0
    now = now or now_utc()
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    days = max(0.0, (now - created_at).total_seconds() / 86400)
    return math.exp(-days / 30.0)


def record_event(
    db: Session,
    user_id: str,
    kind: str,
    summary: str,
    *,
    persona_id: str | None = None,
    post_id: str | None = None,
    detail: dict | None = None,
    source: str = "ai_reply",
    weight: float = 1.0,
) -> MemoryEvent:
    text = " ".join((summary or "").split())[:1200]
    vector, embed_model = embed_with_model(text)
    event = MemoryEvent(
        user_id=user_id,
        persona_id=persona_id,
        post_id=post_id,
        kind=kind[:16],
        summary=text,
        detail=detail or {},
        weight=max(0.05, min(1.0, float(weight))),
        embedding=vector,
        embedding_model=embed_model,
        source=source[:16],
    )
    db.add(event)
    db.flush()
    return event


def record_persona_turn(
    db: Session,
    user_id: str,
    post: Post,
    replies: list[dict],
    *,
    source: str = "ai_reply",
) -> None:
    """Write one event per AI persona reply; keeps the event stream cheap."""
    for item in replies[:4]:
        persona = item.get("persona")
        body = " ".join(str(item.get("body") or "").split())
        if persona is None or not body:
            continue
        record_event(
            db,
            user_id,
            "chat",
            f"在《{post.title}》里，{persona.name}聊到：{body[:300]}",
            persona_id=persona.id,
            post_id=post.id,
            detail={"topic": post.topic, "domain": post.domain, "persona": persona.key},
            source=source,
        )


def retrieve(
    db: Session,
    user_id: str,
    query: str,
    *,
    limit: int = 6,
    persona_id: str | None = None,
) -> list[dict]:
    rows = list(
        db.scalars(
            select(MemoryEvent)
            .where(MemoryEvent.user_id == user_id)
            .order_by(MemoryEvent.created_at.desc())
            .limit(500)
        ).all()
    )
    if not rows:
        return []
    probe, _ = embed_with_model(query, as_query=True)
    now = now_utc()
    scored = []
    for row in rows:
        if persona_id and row.persona_id != persona_id:
            continue
        score = (
            0.45 * cosine(probe, list(row.embedding or []))
            + 0.35 * lexical_overlap(query, row.summary)
            + 0.12 * recency_score(row.created_at, now)
            + 0.08 * float(row.weight or 0.0)
        )
        scored.append((score, row))
    scored.sort(key=lambda item: (-item[0], item[1].id))
    return [
        {
            "id": row.id,
            "kind": row.kind,
            "summary": row.summary,
            "score": round(score, 4),
            "created_at": row.created_at.isoformat() if row.created_at else "",
        }
        for score, row in scored[: max(1, min(20, limit))]
    ]


def _trait_hits(rows: list[MemoryEvent]) -> dict[str, int]:
    hits: dict[str, int] = {}
    for row in rows:
        text = f"{row.summary} {row.detail or ''}"
        for trait, words in TRAIT_KEYWORDS.items():
            if any(word in text for word in words):
                hits[trait] = hits.get(trait, 0) + 1
    return hits


def consolidate(db: Session, user_id: str) -> UserModel:
    rows = list(
        db.scalars(
            select(MemoryEvent)
            .where(MemoryEvent.user_id == user_id)
            .order_by(MemoryEvent.created_at.desc())
            .limit(500)
        ).all()
    )
    now = now_utc()
    for row in rows:
        created = row.created_at or now
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        days = max(0.0, (now - created).total_seconds() / 86400)
        row.weight = round(max(0.02, min(1.0, float(row.weight or 1.0) * (0.98 ** days))), 4)

    # 修剪：太旧且太轻的事件删掉；超过 500 条只留最近的
    stale = [
        row for row in rows
        if float(row.weight or 0) < 0.12 and (now - (row.created_at or now).replace(tzinfo=timezone.utc)).days > 120
    ]
    for row in stale:
        db.delete(row)
    rows = [row for row in rows if row not in stale][:500]

    hits = _trait_hits(rows)
    ranked = [name for name, _ in sorted(hits.items(), key=lambda item: (-item[1], item[0]))][:5]
    topics = sorted({str((row.detail or {}).get("topic") or "") for row in rows if (row.detail or {}).get("topic")})
    model = db.get(UserModel, user_id)
    if model is None:
        model = UserModel(user_id=user_id, summary="", traits={}, event_count=0, version=1)
        db.add(model)

    parts = []
    if topics:
        parts.append(f"长期在 {len(topics)} 个主题上互动：" + "、".join(topics[-6:]))
    if ranked:
        parts.append("更吃：" + "、".join(ranked))
    if rows:
        parts.append(f"累计 {len(rows)} 条记忆，最近一次是「{rows[0].summary[:60]}」")
    model.summary = "；".join(parts)[:1000]
    model.traits = {"preferred": ranked, "topics": topics[-10:], "event_count": len(rows)}
    model.event_count = len(rows)

    # 旧的人格卡片摘要同步一份，保持兼容
    legacy = db.scalars(
        select(PersonaMemory).where(PersonaMemory.user_id == user_id)
    ).all()
    for item in legacy:
        if not item.summary and model.summary:
            item.summary = model.summary[:400]

    db.flush()
    return model


def context_text(
    db: Session,
    user_id: str,
    query: str,
    *,
    persona_id: str | None = None,
    limit: int = 5,
) -> str:
    items = retrieve(db, user_id, query, limit=limit, persona_id=persona_id)
    if not items:
        return ""
    lines = ["你们之前聊过（按相关度）：" + "；".join(f"{item['summary'][:120]}" for item in items)]
    return "\n".join(lines)[:2000]


def events_payload(db: Session, user_id: str, limit: int = 50) -> list[dict]:
    rows = list(
        db.scalars(
            select(MemoryEvent)
            .where(MemoryEvent.user_id == user_id)
            .order_by(MemoryEvent.created_at.desc())
            .limit(max(1, min(200, limit)))
        ).all()
    )
    return [
        {
            "id": row.id,
            "kind": row.kind,
            "summary": row.summary,
            "weight": round(float(row.weight or 0), 3),
            "source": row.source,
            "created_at": row.created_at.isoformat() if row.created_at else "",
            "topic": (row.detail or {}).get("topic", ""),
        }
        for row in rows
    ]


def model_payload(db: Session, user_id: str) -> dict:
    model = db.get(UserModel, user_id)
    if model is None:
        model = consolidate(db, user_id)
    return {
        "summary": model.summary,
        "traits": model.traits or {},
        "event_count": model.event_count,
        "version": model.version,
        "updated_at": model.updated_at.isoformat() if model.updated_at else "",
    }


def delete_event(db: Session, user_id: str, event_id: str) -> bool:
    row = db.get(MemoryEvent, event_id)
    if row is None or row.user_id != user_id:
        return False
    db.delete(row)
    db.flush()
    return True


def forget_all(db: Session, user_id: str) -> int:
    count = db.scalar(
        select(func.count()).select_from(MemoryEvent).where(MemoryEvent.user_id == user_id)
    ) or 0
    db.execute(delete(MemoryEvent).where(MemoryEvent.user_id == user_id))
    model = db.get(UserModel, user_id)
    if model is not None:
        model.summary = ""
        model.traits = {}
        model.event_count = 0
        model.version += 1
    for legacy in db.scalars(select(PersonaMemory).where(PersonaMemory.user_id == user_id)).all():
        legacy.summary = ""
        legacy.topics = []
        legacy.recent_points = []
    db.flush()
    return int(count)


def decay_all(db: Session, days: int = 7) -> int:
    """Optional maintenance: decay every memory, used by admin/cron."""
    rows = db.scalars(select(MemoryEvent)).all()
    for row in rows:
        row.weight = max(0.02, float(row.weight or 1.0) * (0.98 ** max(1, days)))
    db.flush()
    return len(rows)
