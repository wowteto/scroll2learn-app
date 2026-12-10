"""Learning engine: events, evidence levels, quizzes, review scheduling, goals."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    KnowledgeEdge,
    KnowledgeNode,
    LearningEvent,
    Notification,
    Post,
    PostKnowledge,
    QuizAttempt,
    User,
    UserMastery,
    UserProfile,
)
from app.services import ai
from app.services.prompts import get_prompt, render_template
from app.timeutils import iso_utc

REVIEW_INTERVALS = [1, 3, 7, 14, 30, 60]
EVIDENCE_ORDER = {"interest": 0, "participation": 1, "understanding": 2, "mastery": 3}
DOMAIN_KEYWORDS = {
    "计算机科学": ["计算机", "编程", "代码", "程序", "cs", "电脑", "软件", "网络", "数据库", "操作系统"],
    "数学": ["数学", "代数", "几何", "微积分", "概率", "统计", "方程"],
    "人工智能": ["人工智能", "ai", "机器学习", "深度学习", "大模型", "llm", "神经网络", "提示词"],
    "物理学": ["物理", "力学", "相对论", "量子", "热力学", "光", "宇宙"],
    "生物学": ["生物", "细胞", "基因", "dna", "免疫", "进化", "生态"],
    "心理学": ["心理", "记忆", "注意力", "情绪", "行为", "认知", "学习法"],
}


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def touch_streak(profile: UserProfile) -> None:
    today = date.today()
    if profile.last_active_date == today:
        return
    if profile.last_active_date is not None and profile.last_active_date == today - timedelta(days=1):
        profile.streak_days = (profile.streak_days or 0) + 1
    else:
        profile.streak_days = 1
    profile.last_active_date = today


def get_or_create_mastery(db: Session, user_id: str, node_id: str) -> UserMastery:
    mastery = db.scalar(
        select(UserMastery).where(UserMastery.user_id == user_id, UserMastery.node_id == node_id)
    )
    if mastery is None:
        mastery = UserMastery(user_id=user_id, node_id=node_id, score=0, evidence_level="interest")
        db.add(mastery)
        db.flush()
    return mastery


def promote_evidence(mastery: UserMastery, level: str) -> None:
    if EVIDENCE_ORDER.get(level, 0) > EVIDENCE_ORDER.get(mastery.evidence_level, 0):
        mastery.evidence_level = level


def record_event(
    db: Session,
    user: User,
    profile: UserProfile,
    event_type: str,
    *,
    post: Post | None = None,
    node: KnowledgeNode | None = None,
    payload: dict | None = None,
) -> LearningEvent:
    event = LearningEvent(
        user_id=user.id,
        post_id=post.id if post else None,
        node_id=node.id if node else None,
        type=event_type,
        payload=payload or {},
    )
    db.add(event)
    touch_streak(profile)

    if node is not None and event_type in {"view", "like", "collect", "comment", "question"}:
        mastery = get_or_create_mastery(db, user.id, node.id)
        touch_streak(profile)
        if event_type in {"view", "like"}:
            promote_evidence(mastery, "interest")
        if event_type in {"collect", "comment", "question"}:
            promote_evidence(mastery, "participation")
        mastery.last_studied_at = now_utc()
    return event


def _review_interval(streak: int) -> int:
    index = min(max(streak - 1, 0), len(REVIEW_INTERVALS) - 1)
    return REVIEW_INTERVALS[index]


def _consecutive_failures(db: Session, user_id: str, node_id: str, limit: int = 5) -> int:
    rows = db.scalars(
        select(QuizAttempt)
        .where(QuizAttempt.user_id == user_id, QuizAttempt.node_id == node_id)
        .order_by(QuizAttempt.created_at.desc())
        .limit(limit)
    ).all()
    count = 0
    for row in rows:
        if row.passed:
            break
        count += 1
    return count


def quiz_tiers(node: KnowledgeNode) -> list[dict]:
    """Return 1..3 difficulty tiers; legacy flat quiz becomes level 1."""
    quiz = node.quiz or {}
    tiers = quiz.get("tiers")
    if isinstance(tiers, list) and tiers:
        out = []
        for index, tier in enumerate(tiers, start=1):
            if isinstance(tier, dict) and tier.get("question"):
                out.append({**tier, "level": index})
        if out:
            return out
    return [{**quiz, "level": 1}] if quiz.get("question") else []


def grade_quiz(
    db: Session,
    user: User,
    profile: UserProfile,
    node: KnowledgeNode,
    answers: list,
    post_id: str | None,
    level: int = 1,
) -> dict:
    tiers = quiz_tiers(node)
    if not tiers:
        raise ValueError("这个知识点还没有测验")
    tier = tiers[max(0, min(len(tiers) - 1, level - 1))]
    quiz = tier
    level = int(tier.get("level", 1))
    correct_index = int(quiz.get("answer", -1))
    correct = bool(answers) and int(answers[0]) == correct_index
    mastery = get_or_create_mastery(db, user.id, node.id)
    mastery.attempts += 1
    mastery.last_studied_at = now_utc()

    if correct:
        mastery.correct += 1
        mastery.streak += 1
        gain = {1: 8, 2: 10, 3: 12}.get(level, 8)
        mastery.score = min(100, mastery.score + gain)
        promote_evidence(mastery, "mastery" if mastery.score >= 80 and mastery.streak >= 2 else "understanding")
        days = _review_interval(mastery.streak)
        mastery.next_review_at = now_utc() + timedelta(days=days)
    else:
        mastery.streak = 0
        mastery.score = max(0, mastery.score - 2)
        promote_evidence(mastery, "understanding")
        mastery.next_review_at = now_utc() + timedelta(days=1)

    chosen_text = ""
    options = quiz.get("options") or []
    if answers and 0 <= int(answers[0]) < len(options):
        chosen_text = str(options[int(answers[0])])
    correct_text = str(options[correct_index]) if 0 <= correct_index < len(options) else ""

    consecutive = _consecutive_failures(db, user.id, node.id) + (0 if correct else 1)
    wrong_reason = ""
    retry_hint = ""
    support = None
    if not correct:
        wrong_reason = (
            f"你选了「{chosen_text}」，但题目问的是「{str(quiz.get('question', ''))[:40]}」；"
            f"正确选项是「{correct_text}」。"
        )
        retry_hint = (
            "换一种讲法：先用一个生活例子解释正确选项，再找出你选的选项在什么情况下才对。"
            if level == 1
            else "换一种讲法：先找能推翻你选项的反例，再说说正确选项成立的条件。"
        )
        if consecutive >= 2:
            from app.models import KnowledgeEdge

            edge = db.scalar(
                select(KnowledgeEdge)
                .where(KnowledgeEdge.to_node_id == node.id, KnowledgeEdge.relation == "prerequisite")
            )
            from app.models import KnowledgeNode as _KN

            parent = db.get(_KN, edge.from_node_id) if edge else None
            support = {
                "node": {"slug": parent.slug, "name": parent.name} if parent else None,
                "reason": "连续答错，先回到前置知识更稳。" if parent else "连续答错，先降到更简单的一档。",
            }

    attempt = QuizAttempt(
        user_id=user.id,
        node_id=node.id,
        post_id=post_id,
        answers=[str(item) for item in answers],
        score=100 if correct else 0,
        passed=correct,
        level=level,
    )
    db.add(attempt)
    record_event(
        db,
        user,
        profile,
        "quiz",
        node=node,
        payload={"correct": correct, "answers": answers, "score": mastery.score, "level": level},
    )
    db.flush()

    return {
        "correct": correct,
        "answer_index": correct_index,
        "explanation": quiz.get("explanation", ""),
        "mastery": {
            "node_id": node.id,
            "slug": node.slug,
            "name": node.name,
            "score": mastery.score,
            "evidence_level": mastery.evidence_level,
            "streak": mastery.streak,
            "next_review_at": iso_utc(mastery.next_review_at),
        },
        "level": level,
        "tier_count": len(tiers),
        "wrong_reason": wrong_reason,
        "retry_hint": retry_hint,
        "consecutive_wrong": consecutive,
        "easier_level": max(1, level - 1),
        "support": support,
        "next_level": level + 1 if level < len(tiers) else None,
        "message": f"答对了，掌握度 +{gain if correct else 0}。" if correct else "没关系，先把解析看完，明天会更早复习。",
    }


def review_node(db: Session, user: User, profile: UserProfile, node: KnowledgeNode) -> dict:
    mastery = get_or_create_mastery(db, user.id, node.id)
    mastery.score = min(100, mastery.score + 5)
    mastery.streak += 1
    mastery.last_studied_at = now_utc()
    promote_evidence(mastery, "mastery" if mastery.score >= 80 and mastery.streak >= 2 else "understanding")
    mastery.next_review_at = now_utc() + timedelta(days=_review_interval(mastery.streak))
    record_event(db, user, profile, "review", node=node, payload={"score": mastery.score})
    db.flush()
    return {
        "node_id": node.id,
        "slug": node.slug,
        "name": node.name,
        "score": mastery.score,
        "evidence_level": mastery.evidence_level,
        "next_review_at": iso_utc(mastery.next_review_at),
        "message": "复习完成。下次间隔已延长，不用一次学太久。",
    }


def offline_goal_plan(goal: str, nodes: list[KnowledgeNode], domains: list[str]) -> dict:
    lowered = goal.lower()
    matched_domain = ""
    for domain, keywords in DOMAIN_KEYWORDS.items():
        if any(keyword in lowered for keyword in keywords):
            matched_domain = domain
            break

    if not matched_domain:
        return {
            "domain": "",
            "reason": "当前 MVP 的公共知识库覆盖有限，先看看这些主题。",
            "node_slugs": [],
            "suggestions": domains,
            "covered": False,
        }

    domain_nodes = [node for node in nodes if node.domain == matched_domain]
    tokens = [token for token in re.split(r"[^\w\u4e00-\u9fff]+", lowered) if len(token) >= 2]
    scored = []
    for node in domain_nodes:
        haystack = f"{node.name} {node.summary}".lower()
        overlap = sum(1 for token in tokens if token and token in haystack)
        scored.append((overlap, node.difficulty, node))
    scored.sort(key=lambda item: (-item[0], item[1], item[2].name))
    chosen = [node for score, _, node in scored if score > 0][:3]
    if len(chosen) < 3:
        for _, _, node in scored:
            if node not in chosen:
                chosen.append(node)
            if len(chosen) >= 4:
                break
    chosen.sort(key=lambda node: node.difficulty)

    return {
        "domain": matched_domain,
        "reason": f"先从「{matched_domain}」的前置与入门节点开始，按难度逐步推进。",
        "node_slugs": [node.slug for node in chosen],
        "suggestions": [],
        "covered": True,
    }


async def generate_goal_plan(
    db: Session, user: User, goal: str, nodes: list[KnowledgeNode], domains: list[str]
) -> tuple[dict, ai.AIResult]:
    provider = ai.resolve_provider()
    prompt = get_prompt(db, "goal_parse")
    if not provider.offline and not ai.budget_exceeded(db):
        node_list = "\n".join(f"{node.slug}: {node.name}（{node.difficulty}星）" for node in nodes)
        variables = {
            "goal": goal,
            "covered_domains": "、".join(domains),
            "nodes": node_list,
        }
        system = render_template(prompt.body, variables) if prompt else "返回 JSON 学习计划。"
        messages = [
            {"role": "system", "content": "你是刷学的学习规划器，只输出 JSON。"},
            {"role": "user", "content": system},
        ]
        result = await ai.chat("eval", messages, json_mode=True, user_id=user.id)
        if result.success:
            try:
                parsed = ai.parse_json_object(result.text)
                slugs = [str(item) for item in parsed.get("node_slugs", [])]
                known = {node.slug for node in nodes}
                valid = [slug for slug in slugs if slug in known][:6]
                if valid:
                    ai.log_result(db, result, user_id=user.id, prompt_key="goal_parse", prompt_version=prompt.version if prompt else "")
                    return {
                        "domain": str(parsed.get("domain", "")),
                        "reason": str(parsed.get("reason", "")),
                        "node_slugs": valid,
                        "suggestions": [str(item) for item in parsed.get("suggestions", [])][:6],
                        "covered": True,
                    }, result
            except (ValueError, json.JSONDecodeError):
                pass
        ai.log_result(db, result, user_id=user.id, prompt_key="goal_parse", prompt_version=prompt.version if prompt else "")

    plan = offline_goal_plan(goal, nodes, domains)
    result = ai.offline_result("eval", str(plan), tokens_in=ai.estimate_tokens(goal))
    ai.log_result(db, result, user_id=user.id, prompt_key="goal_parse", prompt_version=prompt.version if prompt else "")
    return plan, result


def offline_explain_eval(node: KnowledgeNode, text: str) -> dict:
    clean = re.sub(r"\s+", "", text)
    if len(clean) < 15:
        return {"score": 10, "passed": False, "feedback": "太短了：试着用自己的话解释一个要点，并给一个例子。", "missing": [node.summary]}
    target = f"{node.name}{node.summary}"
    grams_target = {target[i : i + 2] for i in range(max(1, len(target) - 1))}
    grams_text = {clean[i : i + 2] for i in range(max(1, len(clean) - 1))}
    overlap = len(grams_target & grams_text) / max(1, len(grams_target))
    score = int(min(100, 20 + overlap * 220 + (8 if len(clean) >= 60 else 0)))
    passed = score >= 60
    if passed:
        feedback = f"抓住了「{node.name}」的核心方向。可以再补一个反例或边界条件。"
    else:
        feedback = f"方向不够清楚：先点明「{node.name}」是什么，再说它解决什么问题。"
    return {"score": score, "passed": passed, "feedback": feedback, "missing": [node.summary]}


async def evaluate_explanation(
    db: Session, user: User, node: KnowledgeNode, text: str
) -> tuple[dict, ai.AIResult]:
    provider = ai.resolve_provider()
    prompt = get_prompt(db, "explain_eval")
    if not provider.offline and not ai.budget_exceeded(db):
        variables = {
            "node_name": node.name,
            "node_summary": node.summary,
            "core_points": node.summary,
            "user_explanation": text,
        }
        system = render_template(prompt.body, variables) if prompt else "返回 JSON 评估。"
        messages = [
            {"role": "system", "content": "你是刷学的学习评估器，只输出 JSON。"},
            {"role": "user", "content": system},
        ]
        result = await ai.chat("eval", messages, json_mode=True, user_id=user.id)
        if result.success:
            try:
                parsed = ai.parse_json_object(result.text)
                score = max(0, min(100, int(parsed.get("score", 0))))
                passed = bool(parsed.get("passed", score >= 60))
                feedback = str(parsed.get("feedback", ""))[:300]
                if feedback:
                    ai.log_result(db, result, user_id=user.id, prompt_key="explain_eval", prompt_version=prompt.version if prompt else "")
                    return {
                        "score": score,
                        "passed": passed,
                        "feedback": feedback,
                        "missing": [str(item) for item in parsed.get("missing", [])][:4],
                    }, result
            except (ValueError, TypeError, json.JSONDecodeError):
                pass
        ai.log_result(db, result, user_id=user.id, prompt_key="explain_eval", prompt_version=prompt.version if prompt else "")

    evaluation = offline_explain_eval(node, text)
    result = ai.offline_result("eval", str(evaluation), tokens_in=ai.estimate_tokens(text))
    ai.log_result(db, result, user_id=user.id, prompt_key="explain_eval", prompt_version=prompt.version if prompt else "")
    return evaluation, result


def apply_explanation(db: Session, user: User, profile: UserProfile, node: KnowledgeNode, evaluation: dict) -> dict:
    mastery = get_or_create_mastery(db, user.id, node.id)
    if evaluation.get("passed"):
        mastery.score = min(100, mastery.score + 6)
        mastery.streak += 1
        mastery.last_studied_at = now_utc()
        promote_evidence(mastery, "understanding" if mastery.score < 80 else "mastery")
        mastery.next_review_at = now_utc() + timedelta(days=3)
    record_event(
        db,
        user,
        profile,
        "explain",
        node=node,
        payload={"passed": bool(evaluation.get("passed")), "score": evaluation.get("score")},
    )
    db.flush()
    return {
        "node_id": node.id,
        "name": node.name,
        "score": mastery.score,
        "evidence_level": mastery.evidence_level,
        "next_review_at": iso_utc(mastery.next_review_at),
    }


def due_reviews(db: Session, user_id: str) -> list[tuple[KnowledgeNode, UserMastery]]:
    rows = db.execute(
        select(KnowledgeNode, UserMastery)
        .join(UserMastery, UserMastery.node_id == KnowledgeNode.id)
        .where(
            UserMastery.user_id == user_id,
            UserMastery.next_review_at.is_not(None),
            UserMastery.next_review_at <= now_utc(),
            UserMastery.score > 0,
        )
        .order_by(UserMastery.next_review_at.asc())
        .limit(12)
    ).all()
    return [(node, mastery) for node, mastery in rows]


def missing_prerequisites(db: Session, user_id: str, node_ids: list[str]) -> list[KnowledgeNode]:
    if not node_ids:
        return []
    edges = db.scalars(
        select(KnowledgeEdge).where(
            KnowledgeEdge.to_node_id.in_(node_ids), KnowledgeEdge.relation == "prerequisite"
        )
    ).all()
    prerequisite_ids = [edge.from_node_id for edge in edges]
    return complete_missing(db, user_id, prerequisite_ids)


def complete_missing(db: Session, user_id: str, node_ids: list[str]) -> list[KnowledgeNode]:
    if not node_ids:
        return []
    done_ids = set(
        db.scalars(
            select(UserMastery.node_id).where(
                UserMastery.user_id == user_id,
                UserMastery.node_id.in_(node_ids),
                UserMastery.score >= 60,
            )
        ).all()
    )
    missing_ids = [node_id for node_id in node_ids if node_id not in done_ids]
    if not missing_ids:
        return []
    return list(db.scalars(select(KnowledgeNode).where(KnowledgeNode.id.in_(missing_ids))).all())


def nodes_for_post(db: Session, post_id: str) -> list[KnowledgeNode]:
    return list(
        db.scalars(
            select(KnowledgeNode)
            .join(PostKnowledge, PostKnowledge.node_id == KnowledgeNode.id)
            .where(PostKnowledge.post_id == post_id)
            .order_by(PostKnowledge.weight.desc())
        ).all()
    )


def create_review_notifications(db: Session, user_id: str) -> None:
    due = due_reviews(db, user_id)
    if not due:
        return
    existing_today = db.scalar(
        select(Notification).where(
            Notification.user_id == user_id,
            Notification.type == "review",
            Notification.created_at >= now_utc() - timedelta(days=1),
        ).limit(1)
    )
    if existing_today:
        return
    first_node, _ = due[0]
    db.add(
        Notification(
            user_id=user_id,
            type="review",
            title=f"{len(due)} 个知识点到复习时间了",
            body=f"先复习「{first_node.name}」就好，不用一次全做完。",
            link="/me",
        )
    )
    db.flush()
