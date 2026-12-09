"""Portable persona/topic packs.

A pack is a plain JSON document so it can live in a git repo, a gist or a forum post:

    {"format": "shuaxue-pack", "version": 1, "kind": "persona" | "topic", ...}

Import is idempotent: personas are keyed by `key`, nodes by `slug`, posts by
(title + domain). Nothing from the local machine (keys, users, materials) is exported.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AIPersona,
    KnowledgeEdge,
    KnowledgeNode,
    Post,
    PostKnowledge,
    PostSource,
    new_id,
)

FORMAT = "shuaxue-pack"
VERSION = 1
KINDS = {"persona", "topic"}
KEY_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,31}$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,79}$")
RELATIONS = {"prerequisite", "related", "contrast"}


class PackError(ValueError):
    """User-facing pack problem (mapped to HTTP 400)."""


CATALOG_DIR = Path(__file__).resolve().parent.parent / "pack_catalog"
ITEM_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


def catalog_items() -> list[dict]:
    """Official starter packs shipped with the repo (read-only)."""
    if not CATALOG_DIR.exists():
        return []
    items: list[dict] = []
    for path in sorted(CATALOG_DIR.glob("*.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            validate_pack(raw)
        except (OSError, ValueError, PackError):
            continue
        data = raw.get("data") or {}
        items.append(
            {
                "id": path.stem,
                "name": str(raw.get("name") or path.stem)[:80],
                "kind": raw.get("kind"),
                "author": str(raw.get("author") or "")[:60],
                "license": str(raw.get("license") or "")[:40],
                "description": str(raw.get("description") or "")[:200],
                "personas": len(data.get("personas") or []),
                "nodes": len(data.get("nodes") or []),
                "edges": len(data.get("edges") or []),
                "posts": len(data.get("posts") or []),
            }
        )
    return items


def catalog_pack(item_id: str) -> dict:
    if not ITEM_ID_RE.match(str(item_id or "")):
        raise PackError("包 id 不合法")
    path = CATALOG_DIR / f"{item_id}.json"
    if not path.exists():
        raise PackError("没有这个官方包")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PackError(f"官方包损坏：{type(exc).__name__}") from exc
    return validate_pack(raw)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _require_text(value, field: str, *, min_len: int = 1, max_len: int = 8000) -> str:
    if not isinstance(value, str):
        raise PackError(f"{field} 必须是字符串")
    text = value.strip()
    if len(text) < min_len:
        raise PackError(f"{field} 太短")
    if len(text) > max_len:
        raise PackError(f"{field} 超过 {max_len} 字符")
    return text


def validate_pack(raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise PackError("包必须是 JSON 对象")
    if raw.get("format") != FORMAT:
        raise PackError(f"不是刷学包（format 需要 {FORMAT}）")
    try:
        version = int(raw.get("version") or 0)
    except (TypeError, ValueError):
        raise PackError("version 必须是数字") from None
    if version != VERSION:
        raise PackError(f"只支持 version {VERSION}，这个包是 {version}")
    kind = str(raw.get("kind") or "")
    if kind not in KINDS:
        raise PackError("kind 只能是 persona 或 topic")
    data = raw.get("data")
    if not isinstance(data, dict):
        raise PackError("缺少 data")
    return raw


def export_persona_pack(db: Session, *, author: str = "") -> dict:
    rows = list(db.scalars(select(AIPersona).order_by(AIPersona.key)).all())
    return {
        "format": FORMAT,
        "version": VERSION,
        "kind": "persona",
        "name": "刷学人格包",
        "author": author,
        "license": "CC-BY-4.0",
        "description": "可直接导入的 AI 教学人格。导入后可在 /setup 或人格设置里看到。",
        "exported_at": _now(),
        "data": {
            "personas": [
                {
                    "key": row.key,
                    "name": row.name,
                    "emoji": row.emoji,
                    "style": row.style,
                    "system_prompt": row.system_prompt,
                }
                for row in rows
            ]
        },
    }


def export_topic_pack(db: Session, *, limit: int = 50) -> dict:
    nodes = list(db.scalars(select(KnowledgeNode).order_by(KnowledgeNode.slug)).all())
    edges = list(db.scalars(select(KnowledgeEdge)).all())
    node_by_id = {node.id: node for node in nodes}
    # 只导出公开内容，私人教材衍生的卡片一律不出本机
    posts = list(
        db.scalars(
            select(Post)
            .where(Post.visibility == "public", Post.status == "published")
            .order_by(Post.published_at.desc())
            .limit(limit)
        ).all()
    )
    post_payload = []
    for row in posts:
        slugs = list(
            db.scalars(
                select(KnowledgeNode.slug)
                .join(PostKnowledge, PostKnowledge.node_id == KnowledgeNode.id)
                .where(PostKnowledge.post_id == row.id)
            ).all()
        )
        sources = list(db.scalars(select(PostSource).where(PostSource.post_id == row.id)).all())
        post_payload.append(
            {
                "title": row.title,
                "summary": row.summary,
                "body": row.body,
                "type": row.type,
                "domain": row.domain,
                "topic": row.topic,
                "difficulty": row.difficulty,
                "learn_goal": row.learn_goal,
                "core_points": list(row.core_points or []),
                "prerequisites": list(row.prerequisites or []),
                "discussion_question": row.discussion_question,
                "node_slugs": [slug for slug in slugs if slug],
                "sources": [
                    {
                        "title": source.title,
                        "url": source.url,
                        "publisher": source.publisher,
                        "credibility": source.credibility,
                    }
                    for source in sources
                ],
            }
        )
    return {
        "format": FORMAT,
        "version": VERSION,
        "kind": "topic",
        "name": "刷学知识包",
        "author": "",
        "license": "CC-BY-4.0",
        "description": "知识节点 + 关系 + 公开卡片。导入后首页会多出这些卡片。",
        "exported_at": _now(),
        "data": {
            "nodes": [
                {
                    "slug": node.slug,
                    "name": node.name,
                    "domain": node.domain,
                    "summary": node.summary,
                    "difficulty": node.difficulty,
                    "quiz": node.quiz or {},
                }
                for node in nodes
            ],
            "edges": [
                {
                    "from": node_by_id[edge.from_node_id].slug if edge.from_node_id in node_by_id else "",
                    "to": node_by_id[edge.to_node_id].slug if edge.to_node_id in node_by_id else "",
                    "relation": edge.relation,
                }
                for edge in edges
            ],
            "posts": post_payload,
        },
    }


def _import_personas(db: Session, data: dict, *, overwrite: bool) -> dict:
    rows = data.get("personas") or []
    if not isinstance(rows, list) or not rows:
        raise PackError("data.personas 不能为空")
    if len(rows) > 50:
        raise PackError("一个包最多 50 个人格")

    created = updated = skipped = 0
    for item in rows:
        if not isinstance(item, dict):
            raise PackError("personas 里每一项都必须是对象")
        key = _require_text(item.get("key"), "persona.key", max_len=32)
        if not KEY_RE.match(key):
            raise PackError(f"persona.key 只能用小写字母/数字/-/_：{key}")
        name = _require_text(item.get("name"), "persona.name", max_len=48)
        emoji = _require_text(item.get("emoji") or "🤖", "persona.emoji", max_len=16)
        style = _require_text(item.get("style") or "balanced", "persona.style", max_len=32)
        prompt = _require_text(item.get("system_prompt"), "persona.system_prompt", max_len=4000)

        existing = db.scalar(select(AIPersona).where(AIPersona.key == key))
        if existing is not None:
            if not overwrite:
                skipped += 1
                continue
            existing.name = name
            existing.emoji = emoji
            existing.style = style
            existing.system_prompt = prompt
            existing.enabled = True
            updated += 1
            continue
        db.add(
            AIPersona(
                id=new_id(),
                key=key,
                name=name,
                emoji=emoji,
                style=style,
                system_prompt=prompt,
                enabled=True,
            )
        )
        created += 1
    db.flush()
    return {"created": created, "updated": updated, "skipped": skipped}


def _import_nodes(db: Session, data: dict) -> tuple[dict, dict[str, KnowledgeNode]]:
    rows = data.get("nodes") or []
    if not isinstance(rows, list):
        raise PackError("data.nodes 必须是数组")
    if len(rows) > 200:
        raise PackError("一个包最多 200 个知识节点")

    created = updated = 0
    by_slug: dict[str, KnowledgeNode] = {}
    for item in rows:
        if not isinstance(item, dict):
            raise PackError("nodes 里每一项都必须是对象")
        slug = _require_text(item.get("slug"), "node.slug", max_len=80)
        if not SLUG_RE.match(slug):
            raise PackError(f"node.slug 只能用小写字母/数字/-/_：{slug}")
        name = _require_text(item.get("name"), "node.name", max_len=120)
        domain = _require_text(item.get("domain"), "node.domain", max_len=64)
        summary = _require_text(item.get("summary"), "node.summary", max_len=2000)
        try:
            difficulty = int(item.get("difficulty") or 1)
        except (TypeError, ValueError):
            difficulty = 1
        difficulty = max(1, min(5, difficulty))
        quiz = item.get("quiz") if isinstance(item.get("quiz"), dict) else None

        existing = db.scalar(select(KnowledgeNode).where(KnowledgeNode.slug == slug))
        if existing is not None:
            existing.name = name
            existing.domain = domain
            existing.summary = summary
            existing.difficulty = difficulty
            if quiz is not None:
                existing.quiz = quiz
            updated += 1
            by_slug[slug] = existing
            continue
        node = KnowledgeNode(
            id=new_id(),
            slug=slug,
            name=name,
            domain=domain,
            summary=summary,
            difficulty=difficulty,
            quiz=quiz,
            status="published",
        )
        db.add(node)
        db.flush()
        by_slug[slug] = node
        created += 1
    return {"created": created, "updated": updated}, by_slug


def _import_edges(db: Session, data: dict, by_slug: dict[str, KnowledgeNode]) -> dict:
    rows = data.get("edges") or []
    if not isinstance(rows, list):
        raise PackError("data.edges 必须是数组")
    if len(rows) > 400:
        raise PackError("一个包最多 400 条关系")

    created = skipped = 0
    for item in rows:
        if not isinstance(item, dict):
            raise PackError("edges 里每一项都必须是对象")
        a = str(item.get("from") or "").strip()
        b = str(item.get("to") or "").strip()
        if a not in by_slug or b not in by_slug or a == b:
            skipped += 1
            continue
        relation = str(item.get("relation") or "prerequisite").strip()
        if relation not in RELATIONS:
            relation = "related"
        exists = db.scalar(
            select(KnowledgeEdge).where(
                KnowledgeEdge.from_node_id == by_slug[a].id,
                KnowledgeEdge.to_node_id == by_slug[b].id,
                KnowledgeEdge.relation == relation,
            )
        )
        if exists is not None:
            skipped += 1
            continue
        db.add(
            KnowledgeEdge(
                id=new_id(),
                from_node_id=by_slug[a].id,
                to_node_id=by_slug[b].id,
                relation=relation,
            )
        )
        created += 1
    db.flush()
    return {"created": created, "skipped": skipped}


def _import_posts(db: Session, data: dict, by_slug: dict[str, KnowledgeNode], pack_name: str) -> dict:
    rows = data.get("posts") or []
    if not isinstance(rows, list):
        raise PackError("data.posts 必须是数组")
    if len(rows) > 100:
        raise PackError("一个包最多 100 张卡")

    author = db.scalar(select(AIPersona).where(AIPersona.enabled.is_(True)).order_by(AIPersona.key))
    if author is None:
        raise PackError("系统里没有任何可用人格，先导入人格包")

    created = skipped = 0
    for item in rows:
        if not isinstance(item, dict):
            raise PackError("posts 里每一项都必须是对象")
        title = _require_text(item.get("title"), "post.title", max_len=200)
        summary = _require_text(item.get("summary"), "post.summary", max_len=1000)
        domain = _require_text(item.get("domain"), "post.domain", max_len=64)
        topic = str(item.get("topic") or domain).strip()[:64] or domain
        body = str(item.get("body") or summary).strip()
        if len(body) > 20000:
            raise PackError("post.body 超过 20000 字符")
        post_type = str(item.get("type") or "EXPLAIN").strip().upper()
        if post_type not in {"EXPLAIN", "HOOK", "DEBATE", "ADVANCED"}:
            post_type = "EXPLAIN"
        try:
            difficulty = max(1, min(5, int(item.get("difficulty") or 1)))
        except (TypeError, ValueError):
            difficulty = 1

        duplicate = db.scalar(select(Post).where(Post.title == title, Post.domain == domain))
        if duplicate is not None:
            skipped += 1
            continue

        core_points = [str(point)[:200] for point in (item.get("core_points") or [])][:8]
        prereqs = [str(point)[:200] for point in (item.get("prerequisites") or [])][:8]
        post = Post(
            id=new_id(),
            author_persona_id=author.id,
            visibility="public",
            type=post_type,
            title=title,
            body=body,
            summary=summary,
            cover={},
            topic=topic,
            domain=domain,
            difficulty=difficulty,
            learn_goal=str(item.get("learn_goal") or f"理解 {topic}")[:500],
            core_points=core_points or [summary[:120]],
            prerequisites=prereqs,
            discussion_question=str(item.get("discussion_question") or f"你怎么理解 {topic}？")[:500],
            ai_generated=True,
            provider=f"pack:{pack_name}"[:32],
            model="curated",
            quality_score=0.9,
            status="published",
        )
        db.add(post)
        db.flush()

        for slug in item.get("node_slugs") or []:
            node = by_slug.get(str(slug))
            if node is not None:
                db.add(PostKnowledge(id=new_id(), post_id=post.id, node_id=node.id))

        for source in item.get("sources") or []:
            if not isinstance(source, dict):
                continue
            url = str(source.get("url") or "").strip()
            if not url.startswith(("http://", "https://")):
                continue
            db.add(
                PostSource(
                    id=new_id(),
                    post_id=post.id,
                    title=str(source.get("title") or url)[:200],
                    url=url[:500],
                    publisher=str(source.get("publisher") or "")[:120],
                    credibility=str(source.get("credibility") or "reference")[:32],
                    note="",
                    verification_status="unverified",
                )
            )
        created += 1
    db.flush()
    return {"created": created, "skipped": skipped}


def import_pack(db: Session, raw: dict, *, overwrite: bool = False) -> dict:
    pack = validate_pack(raw)
    data = pack["data"]
    kind = pack["kind"]
    name = str(pack.get("name") or "未命名包").strip()[:80]
    summary: dict = {"kind": kind, "name": name}

    if kind == "persona":
        summary["personas"] = _import_personas(db, data, overwrite=overwrite)
        return summary

    nodes, by_slug = _import_nodes(db, data)
    edges = _import_edges(db, data, by_slug)
    posts = _import_posts(db, data, by_slug, name)
    summary.update({"nodes": nodes, "edges": edges, "posts": posts})
    return summary


def pack_stats(db: Session) -> dict:
    return {
        "personas": int(db.scalar(select(func.count()).select_from(AIPersona)) or 0),
        "nodes": int(db.scalar(select(func.count()).select_from(KnowledgeNode)) or 0),
        "edges": int(db.scalar(select(func.count()).select_from(KnowledgeEdge)) or 0),
        "pack_posts": int(
            db.scalar(select(func.count()).select_from(Post).where(Post.provider.like("pack:%"))) or 0
        ),
    }
