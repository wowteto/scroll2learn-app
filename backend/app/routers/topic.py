"""User-defined topics: AI splits a goal into subtopic nodes and cards."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import AIPersona, KnowledgeNode, Post, PostKnowledge, User, UserPreference, new_id
from app.services import ai
from app.services.prompts import get_prompt, render_template

router = APIRouter(prefix="/learning/topic", tags=["learning"])


class ExpandIn(BaseModel):
    goal: str = Field(min_length=2, max_length=120)
    count: int = Field(default=4, ge=2, le=6)
    force: bool = False


SPLIT_PROMPT = """把学习目标拆成 {count} 个由浅入深的小关卡。
只输出 JSON：{"subtopics":[{"name":"...","summary":"...","difficulty":1,"quiz":{"question":"...","options":["...","...","..."],"answer":0,"explanation":"..."}}]}
要求：每个 name 不超过 20 字；difficulty 1-3；quiz 必须能单独作答，answer 是正确选项下标。"""


@router.get("")
def current_topic(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    from app.models import UserMastery, UserPreference
    from sqlalchemy import func

    prefs = db.get(UserPreference, user.id)
    active = (prefs.active_topic if prefs else "") or ""
    if not active:
        return {"active_topic": "", "subtopics": [], "mastered": 0, "total": 0}
    nodes = list(
        db.scalars(
            select(KnowledgeNode).where(KnowledgeNode.domain == active[:64]).order_by(KnowledgeNode.difficulty, KnowledgeNode.slug)
        ).all()
    )
    mastery = {row.node_id: row.score for row in db.scalars(select(UserMastery).where(UserMastery.user_id == user.id)).all()}
    subtopics = []
    for node in nodes:
        post_id = db.scalar(
            select(Post.id)
            .join(PostKnowledge, PostKnowledge.post_id == Post.id)
            .where(PostKnowledge.node_id == node.id, Post.status == "published", Post.visibility == "public")
            .limit(1)
        )
        subtopics.append({
            "slug": node.slug,
            "name": node.name,
            "summary": node.summary,
            "difficulty": node.difficulty,
            "score": int(mastery.get(node.id, 0)),
            "quiz_count": len((node.quiz or {}).get("tiers") or []) if isinstance(node.quiz, dict) else 0,
            "post_id": post_id,
        })
    return {
        "active_topic": active,
        "subtopics": subtopics,
        "mastered": sum(1 for item in subtopics if item["score"] >= 70),
        "total": len(subtopics),
    }


@router.post("/expand")
async def expand_topic(
    payload: ExpandIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    provider = ai.resolve_provider()
    if provider.offline:
        raise HTTPException(status_code=503, detail="还没有可用的模型 Key")

    goal = payload.goal.strip()[:64]
    existing = list(
        db.scalars(select(KnowledgeNode).where(KnowledgeNode.domain == goal).order_by(KnowledgeNode.difficulty)).all()
    )
    if existing and not payload.force:
        prefs = db.get(UserPreference, user.id)
        if prefs is None:
            prefs = UserPreference(user_id=user.id, topics=[], persona_settings={}, notification_settings={}, theme="system")
            db.add(prefs)
        prefs.active_topic = goal
        prefs.topics = list(dict.fromkeys([*(prefs.topics or []), goal]))
        db.commit()
        return {
            "ok": True,
            "goal": goal,
            "reused": True,
            "subtopics": [{"slug": node.slug, "name": node.name} for node in existing],
            "posts": [],
            "errors": [],
        }

    persona = db.scalar(select(AIPersona).where(AIPersona.enabled.is_(True)).order_by(AIPersona.key))
    if persona is None:
        raise HTTPException(status_code=400, detail="没有人格可用")

    messages = [
        {"role": "system", "content": "只输出 JSON，不要解释。"},
        {"role": "user", "content": SPLIT_PROMPT.replace("{count}", str(payload.count)) + f"\n目标：{goal}"},
    ]
    split = await ai.chat("eval", messages, json_mode=True, user_id=user.id)
    if not split.success:
        raise HTTPException(status_code=502, detail=f"拆分失败：{split.error}")
    try:
        data = ai.parse_json_object(split.text)
        items = [item for item in (data.get("subtopics") or []) if isinstance(item, dict) and item.get("name")]
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=f"拆分返回格式不对：{exc}") from exc
    if not items:
        raise HTTPException(status_code=502, detail="模型没有给出子主题")

    prompt = get_prompt(db, "post_generate")
    created_nodes: list[dict] = []
    created_posts: list[dict] = []
    errors: list[str] = []
    prefix = "u" + uuid.uuid4().hex[:6]
    for index, item in enumerate(items[: payload.count], start=1):
        name = str(item.get("name") or "").strip()[:120]
        summary = str(item.get("summary") or "").strip()[:500]
        difficulty = max(1, min(3, int(item.get("difficulty") or 1)))
        slug = f"{prefix}-{index}"
        quiz_item = item.get("quiz") if isinstance(item.get("quiz"), dict) else {}
        tiers = []
        if quiz_item.get("question") and isinstance(quiz_item.get("options"), list) and len(quiz_item["options"]) >= 2:
            options = [str(x)[:160] for x in quiz_item["options"]][:4]
            answer = int(quiz_item.get("answer") or 0)
            if 0 <= answer < len(options):
                tiers.append({
                    "question": str(quiz_item["question"])[:300],
                    "options": options,
                    "answer": answer,
                    "explanation": str(quiz_item.get("explanation") or "")[:300],
                })
        node = KnowledgeNode(
            id=new_id(), slug=slug, name=name, domain=goal[:64], summary=summary,
            difficulty=difficulty, quiz={"tiers": tiers} if tiers else {}, status="published" if tiers else "draft",
        )
        db.add(node)
        db.flush()
        created_nodes.append({"slug": slug, "name": name})

        # 每个子关卡配一张卡（同一模型，失败不阻塞其它关卡）
        variables = {"topic": f"{goal}：{name}", "difficulty": str(difficulty), "post_type": "EXPLAIN", "persona": persona.name, "learn_goal": summary or name}
        body = render_template(prompt.body, variables) if prompt else f"写一张关于 {name} 的卡片"
        result = await ai.chat(
            "post",
            [{"role": "system", "content": "只输出 JSON。"}, {"role": "user", "content": body}],
            json_mode=True,
            user_id=user.id,
        )
        if not result.success:
            errors.append(result.error[:80])
            db.delete(node)
            db.flush()
            continue
        try:
            parsed = ai.parse_json_object(result.text)
        except ValueError:
            errors.append("卡片不是 JSON")
            continue
        title = str(parsed.get("title") or name)[:200]
        post = Post(
            id=new_id(), author_persona_id=persona.id, visibility="public", type="EXPLAIN",
            title=title, body=str(parsed.get("body") or summary or name)[:20000],
            summary=str(parsed.get("summary") or summary or name)[:1000], cover={},
            topic=goal[:64], domain=goal[:64], difficulty=difficulty,
            learn_goal=str(parsed.get("learn_goal") or summary or f"理解 {name}")[:500],
            core_points=[str(x)[:200] for x in (parsed.get("core_points") or [])][:8] or [summary[:120] or name],
            prerequisites=[], discussion_question=str(parsed.get("discussion_question") or f"你怎么理解 {name}？")[:500],
            ai_generated=True, provider=result.provider[:32], model=(result.model or "model")[:64],
            quality_score=0.85, status="published",
        )
        db.add(post)
        db.flush()
        db.add(PostKnowledge(id=new_id(), post_id=post.id, node_id=node.id))
        created_posts.append({"id": post.id, "title": title})
        ai.log_result(db, result, user_id=user.id, prompt_key="post_generate", prompt_version=prompt.version if prompt else "")

    prefs = db.get(UserPreference, user.id)
    if prefs is None:
        prefs = UserPreference(user_id=user.id, topics=[], persona_settings={}, notification_settings={}, theme="system")
        db.add(prefs)
    prefs.active_topic = goal
    prefs.topics = list(dict.fromkeys([*(prefs.topics or []), goal]))
    db.commit()
    return {
        "ok": True,
        "goal": goal,
        "subtopics": created_nodes,
        "posts": created_posts,
        "errors": errors[:3],
        "provider": provider.name,
    }
