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
    stage: str | None = Field(default=None, max_length=40)


SPLIT_PROMPT = """把学习目标拆成 {count} 个由浅入深的小关卡。
只输出短 JSON：{"subtopics":[{"name":"...","summary":"...","difficulty":1}]}
要求：name ≤ 20 字；difficulty 1-3；不要输出题目。"""

QUIZ_PROMPT = """为关卡「{name}」出 2 道难度递进的中文选择题（基础 + 变式）。
只输出短 JSON：{"quizzes":[{"question":"...","options":["...","...","..."],"answer":0,"explanation":"..."},{"question":"...","options":["...","...","..."],"answer":0,"explanation":"..."}]}
answer 是正确选项下标；每题 3 个选项。"""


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
    generated = [node for node in nodes if node.slug.startswith("u")]
    if generated:
        nodes = generated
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
    current_marked = False
    for item in subtopics:
        if item["score"] >= 70:
            item["status"] = "mastered"
        elif not current_marked:
            item["status"] = "current"
            current_marked = True
        else:
            item["status"] = "locked"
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

    from app import curricula

    raw_goal = payload.goal.strip()[:64]
    goal = curricula.match_key(raw_goal) or raw_goal
    stage = (payload.stage or "").strip()[:40]
    existing = list(
        db.scalars(select(KnowledgeNode).where(KnowledgeNode.domain == goal).order_by(KnowledgeNode.difficulty)).all()
    )
    if stage:
        from app.models import UserMastery

        order = [item["name"] for item in (curricula.match(goal) or [])]
        if order and stage in order:
            index = order.index(stage)
            if index > 0:
                prev_prefix = order[index - 1] + "·"
                prev_nodes = [node for node in existing if node.name.startswith(prev_prefix)]
                if prev_nodes:
                    mastery = {row.node_id: row.score for row in db.scalars(select(UserMastery).where(UserMastery.user_id == user.id)).all()}
                    if any(int(mastery.get(node.id, 0)) < 70 for node in prev_nodes):
                        raise HTTPException(status_code=409, detail=f"先把「{order[index - 1]}」全部掌握（≥70）再进入下一阶")
        existing = [node for node in existing if node.name.startswith(stage + "·")]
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
        {"role": "system", "content": "只输出一个合法 JSON 对象，不要解释，不要 Markdown。"},
        {"role": "user", "content": SPLIT_PROMPT.replace("{count}", str(min(4, payload.count))) + f"\n目标：{goal}" + (f"\n只拆出「{stage}」这一阶段的入门关卡。" if stage else "")},
    ]
    items: list[dict] = []
    last_error = ""
    for attempt in range(2):
        split = await ai.chat("eval", messages, json_mode=True, user_id=user.id)
        if not split.success:
            last_error = split.error or "拆分失败"
            continue
        try:
            data = ai.parse_json_object(split.text)
            items = [item for item in (data.get("subtopics") or []) if isinstance(item, dict) and item.get("name")]
            if items:
                break
            last_error = "模型没有给出子主题"
        except ValueError as exc:
            last_error = f"拆分返回格式不对：{exc}"
    if not items:
        raise HTTPException(status_code=502, detail=last_error[:160])

    prompt = get_prompt(db, "post_generate")
    created_nodes: list[dict] = []
    created_posts: list[dict] = []
    errors: list[str] = []
    prefix = "u" + uuid.uuid4().hex[:6]
    for index, item in enumerate(items[: min(4, payload.count)], start=1):
        name = str(item.get("name") or "").strip()[:120]
        if stage:
            name = f"{stage}·{name}"[:120]
        summary = str(item.get("summary") or "").strip()[:500]
        difficulty = max(1, min(3, int(item.get("difficulty") or 1)))
        slug = f"{prefix}-{index}"
        tiers = []
        quiz_result = await ai.chat(
            "eval",
            [
                {"role": "system", "content": "只输出一个合法 JSON 对象，不要解释。"},
                {"role": "user", "content": QUIZ_PROMPT.replace("{name}", name)},
            ],
            json_mode=True,
            user_id=user.id,
        )
        if quiz_result.success:
            try:
                quiz_data = ai.parse_json_object(quiz_result.text)
                raw_quizzes = quiz_data.get("quizzes") or []
                for raw in raw_quizzes[:2]:
                    if not isinstance(raw, dict) or not raw.get("question") or not isinstance(raw.get("options"), list):
                        continue
                    options = [str(x)[:160] for x in raw["options"]][:4]
                    answer = int(raw.get("answer") or 0)
                    if len(options) < 2 or not (0 <= answer < len(options)):
                        continue
                    tiers.append({
                        "question": str(raw["question"])[:300],
                        "options": options,
                        "answer": answer,
                        "explanation": str(raw.get("explanation") or "")[:300],
                    })
            except ValueError:
                pass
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
