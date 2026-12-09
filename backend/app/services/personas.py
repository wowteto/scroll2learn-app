"""AI persona selection and discussion reply generation (online + offline)."""

from __future__ import annotations

import hashlib
import json
import re

from itertools import combinations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AIPersona, PersonaMemory, PersonaRelationship, Post, UserPreference
from app.serializers import iso  # noqa: F401  (kept for type-parity imports)
from app.services import ai
from app.services import memory
from app.services.prompts import get_prompt, render_template

PERSONA_KEYS = ["beginner", "expert", "skeptic", "teacher", "practitioner"]

DEFAULT_ENABLED = {key: True for key in PERSONA_KEYS}

TYPE_PREFERENCE = {
    "HOOK": ["beginner", "expert", "practitioner"],
    "EXPLAIN": ["beginner", "teacher", "expert"],
    "DEBATE": ["skeptic", "expert", "teacher"],
    "ADVANCED": ["expert", "practitioner", "skeptic"],
    "REVIEW": ["teacher", "beginner", "practitioner"],
}


def enabled_keys(prefs: UserPreference | None) -> set[str]:
    if prefs is None:
        return {key for key, value in DEFAULT_ENABLED.items() if value}
    settings = prefs.persona_settings or {}
    result = set()
    for key in PERSONA_KEYS:
        value = settings.get(key)
        if isinstance(value, dict):
            if value.get("enabled", True):
                result.add(key)
        elif value is False:
            continue
        else:
            result.add(key)
    return result or set(PERSONA_KEYS)


def extract_mentions(text: str, personas: list[AIPersona]) -> set[str]:
    mentions: set[str] = set()
    for persona in personas:
        if f"@{persona.name}" in text or f"@{persona.key}" in text:
            mentions.add(persona.key)
    if not mentions:
        for match in re.findall(r"@([^\s@，。！？,.!?]+)", text):
            token = match.strip()
            for persona in personas:
                if token.startswith(persona.name) or token.startswith(persona.key):
                    mentions.add(persona.key)
    return mentions


def choose_personas(
    all_personas: list[AIPersona],
    prefs: UserPreference | None,
    post: Post,
    user_comment: str,
    limit: int = 3,
    author_persona: AIPersona | None = None,
) -> list[AIPersona]:
    by_key = {persona.key: persona for persona in all_personas}
    mentions = extract_mentions(user_comment, all_personas)
    enabled = enabled_keys(prefs)
    preferred = TYPE_PREFERENCE.get(post.type, TYPE_PREFERENCE["EXPLAIN"])
    chosen: list[str] = []

    # The post's AI blogger is a long-term character and always participates.
    if author_persona is not None and author_persona.key in by_key:
        chosen.append(author_persona.key)
    for key in mentions:
        if key not in chosen:
            chosen.append(key)
    for key in preferred:
        if key not in chosen and key in enabled:
            chosen.append(key)
    for key in PERSONA_KEYS:
        if len(chosen) >= max(2, limit):
            break
        if key not in chosen and (key in enabled or not chosen):
            chosen.append(key)
    cap = min(4, max(2, limit + len(mentions) + (1 if author_persona else 0)))
    chosen = chosen[:cap]
    return [by_key[key] for key in chosen if key in by_key]


def get_memory(db: Session, user_id: str, persona_id: str) -> PersonaMemory | None:
    return db.scalar(
        select(PersonaMemory).where(
            PersonaMemory.user_id == user_id,
            PersonaMemory.persona_id == persona_id,
        )
    )


def memory_payload(db: Session, user_id: str, persona_id: str) -> dict | None:
    memory = get_memory(db, user_id, persona_id)
    if memory is None or memory.interaction_count <= 0:
        return None
    return {
        "interaction_count": memory.interaction_count,
        "topics": memory.topics or [],
        "recent_points": memory.recent_points or [],
        "summary": memory.summary,
        "last_post_id": memory.last_post_id,
    }


def memory_map(db: Session, user_id: str, persona_ids: list[str]) -> dict[str, PersonaMemory]:
    if not persona_ids:
        return {}
    rows = db.scalars(
        select(PersonaMemory).where(
            PersonaMemory.user_id == user_id,
            PersonaMemory.persona_id.in_(persona_ids),
        )
    ).all()
    return {row.persona_id: row for row in rows}


def touch_memories(
    db: Session,
    user_id: str,
    post: Post,
    nodes,
    replies: list[dict],
) -> None:
    """Persist long-term memory after AI replies. Private to this user."""
    point_names = [node.name for node in nodes][:3]
    for reply in replies:
        persona: AIPersona = reply["persona"]
        memory = get_memory(db, user_id, persona.id)
        if memory is None:
            memory = PersonaMemory(user_id=user_id, persona_id=persona.id, interaction_count=0)
            db.add(memory)
        memory.interaction_count += 1
        topics = list(memory.topics or [])
        if post.topic not in topics:
            topics.append(post.topic)
        topics = topics[-6:]
        points = list(memory.recent_points or [])
        for name in point_names:
            if name not in points:
                points.append(name)
        points = points[-6:]
        memory.topics = topics
        memory.recent_points = points
        memory.last_post_id = post.id
        memory.summary = (
            f"和用户在「{topics[-1]}」聊过 {memory.interaction_count} 次；"
            f"最近关注：{'、'.join(points[-3:]) or post.topic}"
        )
    db.flush()


def memory_prompt(db: Session, user_id: str, personas_list: list[AIPersona]) -> str:
    memories = memory_map(db, user_id, [persona.id for persona in personas_list])
    lines = [f"{persona.name}：{memories[persona.id].summary}" for persona in personas_list if persona.id in memories]
    return "；".join(lines) if lines else "暂无长期记忆"


def relationship_label(interactions: int) -> str:
    if interactions <= 2:
        return "刚认识"
    if interactions <= 5:
        return "常聊"
    return "默契搭档"


def _ordered_pair(a_id: str, b_id: str) -> tuple[str, str]:
    return (a_id, b_id) if a_id < b_id else (b_id, a_id)


def touch_relationships(db: Session, user_id: str, post: Post, replies: list[dict]) -> None:
    """Update AI-to-AI relationship memory for every pair in one discussion."""
    personas_by_id = {reply["persona"].id: reply["persona"] for reply in replies}
    for first, second in combinations(replies, 2):
        a_id, b_id = _ordered_pair(first["persona"].id, second["persona"].id)
        relationship = db.scalar(
            select(PersonaRelationship).where(
                PersonaRelationship.user_id == user_id,
                PersonaRelationship.persona_a_id == a_id,
                PersonaRelationship.persona_b_id == b_id,
            )
        )
        if relationship is None:
            relationship = PersonaRelationship(
                user_id=user_id,
                persona_a_id=a_id,
                persona_b_id=b_id,
                interactions=0,
                affinity=0,
            )
            db.add(relationship)
        relationship.interactions += 1
        relationship.affinity += 1
        relationship.last_topic = post.topic
        name_a = personas_by_id[a_id].name
        name_b = personas_by_id[b_id].name
        relationship.summary = (
            f"{name_a} 和 {name_b} 在「{post.topic}」一起讨论过 {relationship.interactions} 次；"
            f"关系：{relationship_label(relationship.interactions)}"
        )
    db.flush()


def relationships_payload(db: Session, user_id: str, personas_list: list[AIPersona]) -> list[dict]:
    by_id = {persona.id: persona for persona in personas_list}
    rows = db.scalars(
        select(PersonaRelationship)
        .where(PersonaRelationship.user_id == user_id)
        .order_by(PersonaRelationship.interactions.desc())
    ).all()
    result = []
    for row in rows:
        a = by_id.get(row.persona_a_id)
        b = by_id.get(row.persona_b_id)
        if a is None or b is None:
            continue
        result.append(
            {
                "a": {"id": a.id, "name": a.name, "emoji": a.emoji},
                "b": {"id": b.id, "name": b.name, "emoji": b.emoji},
                "interactions": row.interactions,
                "affinity": row.affinity,
                "label": relationship_label(row.interactions),
                "last_topic": row.last_topic,
                "summary": row.summary,
            }
        )
    return result


def relationship_prompt(db: Session, user_id: str, personas_list: list[AIPersona]) -> str:
    pairs = relationships_payload(db, user_id, personas_list)
    if not pairs:
        return "暂无 AI 之间的讨论关系"
    return "；".join(
        f"{pair['a']['name']} ↔ {pair['b']['name']}：{pair['label']}（{pair['interactions']} 次）"
        for pair in pairs[:5]
    )


def _hash_index(text: str, modulo: int) -> int:
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % max(1, modulo)


def _truncate(text: str, limit: int = 46) -> str:
    clean = " ".join(text.split())
    return clean if len(clean) <= limit else clean[: limit - 1] + "…"


def _normalize(text: str) -> str:
    return re.sub(r"\s+", "", text)


def _similar(a: str, b: str) -> bool:
    a, b = _normalize(a), _normalize(b)
    if not a or not b:
        return False
    if a[:24] == b[:24]:
        return True
    grams_a = {a[i : i + 2] for i in range(max(1, len(a) - 1))}
    grams_b = {b[i : i + 2] for i in range(max(1, len(b) - 1))}
    if not grams_a or not grams_b:
        return False
    return len(grams_a & grams_b) / len(grams_a | grams_b) > 0.55


def _facts(post: Post, nodes) -> dict[str, str]:
    core = [str(item) for item in (post.core_points or []) if str(item).strip()]
    core = core or [post.summary]
    node_summary = nodes[0].summary if nodes else post.summary
    return {
        "cp0": core[0],
        "cp1": core[1] if len(core) > 1 else node_summary,
        "cp2": core[2] if len(core) > 2 else post.discussion_question,
        "prereq": str((post.prerequisites or ["先看基础概念"])[0]),
        "node_summary": node_summary,
        "question": post.discussion_question,
    }


def offline_replies(post: Post, nodes, user_comment: str, personas: list[AIPersona], memories: dict | None = None) -> list[dict]:
    facts = _facts(post, nodes)
    clean_comment = re.sub(r"@[^\s，。！？,.!?]+", "", user_comment).strip()
    quote = _truncate(clean_comment or user_comment, 30)
    templates = {
        "beginner": [
            "我卡在一个基础点：{cp0} 到底是什么意思？你说的「{quote}」能举个最小例子吗？",
            "如果我完全没基础，应该先补哪一块？你评论里的「{quote}」我没太跟上。",
        ],
        "expert": [
            "严谨补一句：{cp0}。你提到的「{quote}」要看条件——{cp1} 决定了它成不成立。",
            "先把概念收窄：{cp0} 不等于 {cp1}。你评论里的判断还需要再加一个限定。",
        ],
        "skeptic": [
            "我泼个冷水：如果 {cp1} 不成立，你刚才说的「{quote}」还站得住吗？",
            "这条推理少了一块证据：帖子给的是 {cp0}，但你把它推到了所有情况。",
        ],
        "teacher": [
            "把这条串起来：先补「{prereq}」→ 核心是 {cp0} → 再看 {cp1}。你的问题落在第二层。",
            "用三步复述更稳：① {cp0} ② {cp1} ③ 用一个例子检验。比背结论有用。",
        ],
        "practitioner": [
            "落到实践：找一个你熟悉的场景，检查 {cp0} 是否出现，再用 {cp1} 做个小对照。",
            "你评论里的场景可以这样试：先写下预期，只改一个变量，看结果和 {cp0} 对不对得上。",
        ],
    }
    replies: list[dict] = []
    used: list[str] = []
    for persona in personas:
        options = templates.get(persona.key, templates["expert"])
        start = _hash_index(user_comment + persona.key, len(options))
        body = ""
        for offset in range(len(options)):
            candidate = options[(start + offset) % len(options)].format(**facts, quote=quote)
            if not any(_similar(candidate, prev) for prev in used):
                body = candidate
                break
        if not body:
            body = options[0].format(**facts, quote=quote) + f"（从 {persona.name} 的角度）"
        memory = memories.get(persona.id) if memories else None
        if memory is not None and memory.topics and persona.key in {"teacher", "expert"}:
            body = f"上次我们聊到「{memory.topics[-1]}」，这次接上：{body}"
        used.append(body)
        replies.append({"persona": persona, "body": body})
    if len(replies) >= 2:
        replies[1]["body"] = f"先回应{replies[0]['persona'].name}一句：{replies[1]['body']}"
    return replies


def _validate_provider_replies(
    parsed: dict, allowed: list[AIPersona], user_comment: str
) -> list[dict]:
    by_key = {persona.key: persona for persona in allowed}
    raw = parsed.get("replies")
    if not isinstance(raw, list):
        return []
    replies: list[dict] = []
    used: list[str] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        key = str(item.get("persona", "")).strip()
        body = str(item.get("body", "")).strip()
        persona = by_key.get(key)
        if persona is None or not (8 <= len(body) <= 1200):
            continue
        if any(_similar(body, prev) for prev in used):
            continue
        used.append(body)
        replies.append({"persona": persona, "body": body})
    # Never return a single voice for a multi-persona discussion.
    if len(replies) < 2:
        return []
    return replies[:4]


async def generate_replies(
    db: Session,
    post: Post,
    nodes,
    user_comment: str,
    prefs: UserPreference | None,
    user_id: str,
    all_personas: list[AIPersona],
    author_persona: AIPersona | None = None,
) -> tuple[list[dict], ai.AIResult]:
    chosen = choose_personas(all_personas, prefs, post, user_comment, limit=3, author_persona=author_persona)
    prompt = get_prompt(db, "comment_reply")
    provider = ai.resolve_provider()
    result: ai.AIResult | None = None
    memories = memory_map(db, user_id, [persona.id for persona in chosen])

    if not provider.offline and not ai.budget_exceeded(db):
        facts = _facts(post, nodes)
        variables = {
            "post_title": post.title,
            "post_summary": post.summary,
            "core_points": "；".join(str(item) for item in (post.core_points or [])),
            "sources": "以帖子来源为准，不得新增来源",
            "user_comment": user_comment,
            "personas": "、".join(f"{p.key}={p.name}" for p in chosen),
            "tone": "轻松但严谨",
            "persona_memory": memory.context_text(db, user_id, user_comment) or memory_prompt(db, user_id, chosen),
            "persona_relationships": relationship_prompt(db, user_id, chosen),
        }
        system = render_template(prompt.body, variables) if prompt else "返回 JSON replies。"
        messages = [
            {"role": "system", "content": "你是刷学的 AI 讨论引擎，只能输出 JSON。"},
            {"role": "user", "content": system + f"\n\n帖子：{post.title}\n用户评论：{user_comment}"},
        ]
        result = await ai.chat("debate", messages, json_mode=True, user_id=user_id)
        if result.success:
            try:
                parsed = ai.parse_json_object(result.text)
                validated = _validate_provider_replies(parsed, chosen, user_comment)
                if validated:
                    ai.log_result(db, result, user_id=user_id, prompt_key="comment_reply", prompt_version=prompt.version if prompt else "")
                    memory.record_persona_turn(db, user_id, post, validated, source="ai_reply")
                    memory.consolidate(db, user_id)
                    return validated, result
                result.success = False
                result.error = "provider output failed validation"
            except (json.JSONDecodeError, ValueError) as exc:
                result.success = False
                result.error = f"invalid JSON: {exc}"
        ai.log_result(db, result, user_id=user_id, prompt_key="comment_reply", prompt_version=prompt.version if prompt else "")

    offline = offline_replies(post, nodes, user_comment, chosen, memories=memories)
    offline_result = ai.offline_result(
        "debate",
        json.dumps({"replies": [{"persona": item["persona"].key, "body": item["body"]} for item in offline]}, ensure_ascii=False),
        tokens_in=ai.estimate_tokens(user_comment),
    )
    ai.log_result(db, offline_result, user_id=user_id, prompt_key="comment_reply", prompt_version=prompt.version if prompt else "")
    memory.record_persona_turn(db, user_id, post, offline, source="offline")
    memory.consolidate(db, user_id)
    return offline, offline_result


def offline_summary(post: Post, bodies: list[str]) -> str:
    quotes = [_truncate(body, 70) for body in bodies[:3]]
    while len(quotes) < 2:
        quotes.append("讨论还不够多，暂无更多观点。")
    return (
        f"【AI 总结】这场讨论围绕「{post.title}」展开。\n\n"
        f"共识：大家在尝试用「{post.core_points[0] if post.core_points else post.summary}」解释问题。\n\n"
        f"分歧：有观点强调「{quotes[0]}」，另一条则提醒「{quotes[1]}」，两者的条件并不完全相同。\n\n"
        "还没解决：目前缺少一个可核查的例子或数据来判定哪种解释更适用。"
    )
