"""Dynamic next-step progression: mastery decides what comes next, not page views."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import KnowledgeEdge, KnowledgeNode, LearningEvent, Post, PostKnowledge, User, UserMastery

MASTERED = 70


def _mastery_map(db: Session, user_id: str) -> dict[str, UserMastery]:
    return {row.node_id: row for row in db.scalars(select(UserMastery).where(UserMastery.user_id == user_id)).all()}


def _prereqs(db: Session) -> dict[str, set[str]]:
    mapping: dict[str, set[str]] = {}
    for edge in db.scalars(select(KnowledgeEdge).where(KnowledgeEdge.relation == "prerequisite")).all():
        mapping.setdefault(edge.to_node_id, set()).add(edge.from_node_id)
    return mapping


def _post_for_node(db: Session, node_id: str) -> Post | None:
    return db.scalar(
        select(Post)
        .join(PostKnowledge, PostKnowledge.post_id == Post.id)
        .where(PostKnowledge.node_id == node_id, Post.status == "published", Post.visibility == "public")
        .order_by(Post.quality_score.desc(), Post.published_at.desc())
    )


def next_step(db: Session, user: User, *, domain: str | None = None) -> dict:
    nodes = list(
        db.scalars(
            select(KnowledgeNode).where(KnowledgeNode.status == "published").order_by(KnowledgeNode.difficulty, KnowledgeNode.slug)
        ).all()
    )
    if domain:
        filtered = [node for node in nodes if node.domain == domain]
        generated = [node for node in filtered if node.slug.startswith("u")]
        if generated:
            filtered = generated
        if not filtered:
            linked = set(
                db.scalars(
                    select(PostKnowledge.node_id)
                    .join(Post, Post.id == PostKnowledge.post_id)
                    .where(Post.topic == domain)
                ).all()
            )
            filtered = [node for node in nodes if node.id in linked]
        if not filtered:
            return {
                "done": True,
                "node": None,
                "reason": "这个主题还没有知识点；先在 /learn 生成，或解除锁定。",
                "path": [],
                "post": None,
                "mastered": 0,
                "total": len(nodes),
            }
        nodes = filtered
    mastery = _mastery_map(db, user.id)
    prereqs = _prereqs(db)
    skipped = _recently_skipped(db, user.id)

    def score(node: KnowledgeNode) -> int:
        row = mastery.get(node.id)
        return int(row.score) if row else 0

    ready: list[KnowledgeNode] = []
    blocked: list[KnowledgeNode] = []
    for node in nodes:
        unmet = [pid for pid in prereqs.get(node.id, set()) if score_by_id(pid, mastery) < 60]
        if unmet:
            blocked.append(node)
        elif score(node) < MASTERED and node.id not in skipped:
            ready.append(node)

    ordered = sorted(ready, key=lambda node: (score(node), node.difficulty, node.slug))
    target = ordered[0] if ordered else None
    mastered_nodes = [node for node in nodes if score(node) >= MASTERED]

    path = []
    for node in nodes[:12]:
        if node.id == (target.id if target else ""):
            status = "current"
        elif score(node) >= MASTERED:
            status = "mastered"
        elif node in blocked:
            status = "locked"
        else:
            status = "ready"
        path.append({"slug": node.slug, "name": node.name, "domain": node.domain, "status": status, "score": score(node)})

    post = _post_for_node(db, target.id) if target is not None else None
    if target is None:
        return {
            "done": True,
            "node": None,
            "reason": "这个方向的节点都掌握了，去别的主题或做主动解释巩固。",
            "path": path,
            "post": None,
            "mastered": len(mastered_nodes),
            "total": len(nodes),
        }

    unmet_names = []
    for pid in prereqs.get(target.id, set()):
        if score_by_id(pid, mastery) < 60:
            node = next((n for n in nodes if n.id == pid), None)
            unmet_names.append(node.name if node else pid)

    reason = (
        f"前置还不牢：{'、'.join(unmet_names)}，先把它们补到 60。"
        if unmet_names
        else f"掌握度 {score(target)}/{MASTERED}，先做这一关的小测；过了再往后推。"
    )
    return {
        "done": False,
        "node": {"slug": target.slug, "name": target.name, "domain": target.domain, "difficulty": target.difficulty},
        "reason": reason,
        "path": path,
        "post": {"id": post.id, "title": post.title} if post else None,
        "mastered": len(mastered_nodes),
        "total": len(nodes),
    }


def _recently_skipped(db: Session, user_id: str) -> set[str]:
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import select as _select

    cutoff = datetime.now(timezone.utc) - timedelta(days=14)
    rows = db.scalars(
        _select(LearningEvent).where(
            LearningEvent.user_id == user_id,
            LearningEvent.type == "skip_node",
            LearningEvent.created_at >= cutoff,
        )
    ).all()
    return {row.node_id for row in rows if row.node_id}


def score_by_id(node_id: str, mastery: dict[str, UserMastery]) -> int:
    row = mastery.get(node_id)
    return int(row.score) if row else 0


def advance_hint(db: Session, user: User, node_id: str) -> str:
    """After a quiz/explanation: what unlocks next."""
    node = db.get(KnowledgeNode, node_id)
    if node is None:
        return ""
    steps = []
    for edge in db.scalars(select(KnowledgeEdge).where(KnowledgeEdge.from_node_id == node_id)).all():
        child = db.get(KnowledgeNode, edge.to_node_id)
        if child and edge.relation == "prerequisite":
            steps.append(child.name)
    if not steps:
        return f"「{node.name}」没有下一关，可以换主题。"
    return f"「{node.name}」之后可以进入：{'、'.join(steps[:3])}。"
