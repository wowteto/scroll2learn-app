"""Idempotent database seeding for the public knowledge base."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AIPersona,
    Comment,
    KnowledgeEdge,
    KnowledgeNode,
    Post,
    PostKnowledge,
    PostSource,
    new_id,
)
from app.quiz_tiers import TIERS as QUIZ_TIERS
from app.seed_data import EDGES, NODES, PERSONAS
from app.seed_posts import POSTS
from app.services.prompts import upsert_prompt_templates


def _seed_personas(db: Session) -> dict[str, AIPersona]:
    existing = {persona.key: persona for persona in db.scalars(select(AIPersona)).all()}
    for item in PERSONAS:
        if item["key"] in existing:
            continue
        persona = AIPersona(**item, enabled=True)
        db.add(persona)
        existing[item["key"]] = persona
    db.flush()
    return existing


def _seed_nodes(db: Session) -> tuple[dict[str, KnowledgeNode], set[str]]:
    existing = {node.slug: node for node in db.scalars(select(KnowledgeNode)).all()}
    seeded: set[str] = set()
    for item in NODES:
        if item["slug"] in existing:
            continue
        node = KnowledgeNode(**item, status="published")
        db.add(node)
        existing[item["slug"]] = node
        seeded.add(item["slug"])
    db.flush()

    existing_edges = {
        (edge.from_node_id, edge.to_node_id, edge.relation)
        for edge in db.scalars(select(KnowledgeEdge)).all()
    }
    for from_slug, to_slug, relation in EDGES:
        if from_slug not in existing or to_slug not in existing:
            continue
        key = (existing[from_slug].id, existing[to_slug].id, relation)
        if key in existing_edges:
            continue
        db.add(
            KnowledgeEdge(
                from_node_id=existing[from_slug].id,
                to_node_id=existing[to_slug].id,
                relation=relation,
            )
        )
        existing_edges.add(key)
    db.flush()
    return existing, seeded


def _seed_posts(db: Session, personas: dict[str, AIPersona], nodes: dict[str, KnowledgeNode]) -> int:
    if db.scalar(select(func.count(Post.id))) > 0:
        return 0

    base_time = datetime.now(timezone.utc)
    for index, item in enumerate(POSTS):
        author = personas.get(item["author"]) or personas["teacher"]
        published_at = base_time - timedelta(days=index % 18, hours=index * 2)
        post = Post(
            author_persona_id=author.id,
            type=item["type"],
            title=item["title"],
            body=item["body"],
            summary=item["summary"],
            cover=item["cover"],
            topic=item["topic"],
            domain=item["domain"],
            difficulty=item["difficulty"],
            learn_goal=item["learn_goal"],
            core_points=item["core_points"],
            prerequisites=item["prerequisites"],
            discussion_question=item["discussion_question"],
            ai_generated=True,
            provider=item["provider"],
            model=item["model"],
            quality_score=item["quality"],
            like_count_ai=item["likes_ai"],
            comment_count_ai=0,
            status="published",
            published_at=published_at,
        )
        db.add(post)
        db.flush()

        for title, url, publisher in item["sources"]:
            db.add(
                PostSource(
                    post_id=post.id,
                    title=title,
                    url=url,
                    publisher=publisher,
                    credibility="reference",
                    note="公共知识库参考来源",
                )
            )

        for position, slug in enumerate(item["nodes"]):
            node = nodes.get(slug)
            if node is None:
                continue
            db.add(
                PostKnowledge(
                    post_id=post.id,
                    node_id=node.id,
                    weight=round(1.0 - position * 0.1, 3),
                )
            )

        _seed_ai_comments(db, post)
    db.flush()
    return len(POSTS)


def _seed_ai_comments(db: Session, post: Post) -> None:
    """Seed two clearly-labelled AI comments and one nested reply."""
    beginner = db.scalar(select(AIPersona).where(AIPersona.key == "beginner"))
    expert = db.scalar(select(AIPersona).where(AIPersona.key == "expert"))
    teacher = db.scalar(select(AIPersona).where(AIPersona.key == "teacher"))
    if beginner is None or expert is None or teacher is None:
        return

    core = [str(item) for item in (post.core_points or [post.summary])]
    first = core[0]
    second = core[1] if len(core) > 1 else post.summary

    root_id = new_id()
    roots = [
        Comment(
            id=root_id,
            post_id=post.id,
            user_id=None,
            parent_id=None,
            root_id=root_id,
            depth=0,
            body=f"我有个基础问题：这条里的「{first}」到底解决什么问题？是不是和「{post.discussion_question}」有关？",
            is_ai=True,
            persona_id=beginner.id,
            provider="seed-curated",
            model="reviewed-template",
            status="active",
        ),
        Comment(
            post_id=post.id,
            user_id=None,
            parent_id=None,
            root_id=None,
            depth=0,
            body=f"把这条串一下：先理解「{first}」，再看「{second}」。重点是分清两者的边界，而不是背结论。",
            is_ai=True,
            persona_id=teacher.id,
            provider="seed-curated",
            model="reviewed-template",
            status="active",
        ),
    ]
    for comment in roots:
        db.add(comment)
    db.flush()
    roots[1].root_id = roots[1].id

    db.add(
        Comment(
            post_id=post.id,
            user_id=None,
            parent_id=roots[0].id,
            root_id=root_id,
            depth=1,
            body=f"严谨说：{first} 是核心，但成立有条件——{second}。如果条件变化，结论也要跟着调整。",
            is_ai=True,
            persona_id=expert.id,
            provider="seed-curated",
            model="reviewed-template",
            status="active",
        )
    )
    db.flush()
    count = db.scalar(select(func.count(Comment.id)).where(Comment.post_id == post.id, Comment.is_ai.is_(True)))
    post.comment_count_ai = int(count or 0)


def _seed_quiz_tiers(db: Session) -> int:
    updated = 0
    for slug, tiers in QUIZ_TIERS.items():
        node = db.scalar(select(KnowledgeNode).where(KnowledgeNode.slug == slug))
        if node is None:
            continue
        quiz = node.quiz if isinstance(node.quiz, dict) else {}
        if isinstance(quiz.get("tiers"), list) and quiz["tiers"]:
            continue
        node.quiz = {"tiers": tiers}
        updated += 1
    db.flush()
    return updated


def seed_database(db: Session) -> dict:
    personas = _seed_personas(db)
    nodes, new_nodes = _seed_nodes(db)
    from app.config import get_settings

    new_posts = _seed_posts(db, personas, nodes) if get_settings().seed_posts else 0
    prompts = upsert_prompt_templates(db)
    tiers = _seed_quiz_tiers(db)
    db.commit()
    return {"new_posts": new_posts, "new_nodes": len(new_nodes), "new_prompts": prompts, "quiz_tiers": tiers}
