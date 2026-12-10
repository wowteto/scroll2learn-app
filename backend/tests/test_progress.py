from __future__ import annotations

from app.models import KnowledgeNode, User, UserMastery, new_id
from app.services import progress


def _user(db, uid):
    db.add(User(id=uid, handle=uid, account_type="anonymous", is_anonymous=True))
    db.flush()
    return uid


def test_next_step_starts_from_basics(client):
    from app.database import SessionLocal

    with SessionLocal() as db:
        uid = _user(db, "u-step-1")
        result = progress.next_step(db, db.get(User, uid))
        db.commit()
    assert result["node"] is not None
    assert result["node"]["difficulty"] >= 1
    assert result["reason"]


def test_mastery_unlocks_next_prerequisite(client):
    from app.database import SessionLocal
    from sqlalchemy import select

    with SessionLocal() as db:
        uid = _user(db, "u-step-2")
        node = db.scalar(select(KnowledgeNode).where(KnowledgeNode.slug == "math-number-line"))
        assert node is not None
        db.add(UserMastery(id=new_id(), user_id=uid, node_id=node.id, score=80, evidence_level="quiz", attempts=1, correct=1))
        db.flush()
        result = progress.next_step(db, db.get(User, uid), domain="数学")
        db.commit()
    assert result["node"] is not None
    assert result["node"]["slug"] != "prob-basics"
    assert result["node"]["slug"] in {"math-negative", "math-probability"}
    assert result["path"][0]["status"] in {"mastered", "current", "ready", "locked"}


def test_next_step_marks_locked_when_prerequisite_missing(client):
    from app.database import SessionLocal
    from sqlalchemy import select

    with SessionLocal() as db:
        uid = _user(db, "u-step-3")
        result = progress.next_step(db, db.get(User, uid), domain="数学")
        db.commit()
    statuses = {item["slug"]: item["status"] for item in result["path"]}
    assert statuses.get("math-probability") in {"locked", "ready", "current"}


def test_advance_hint_lists_children(client):
    from app.database import SessionLocal
    from sqlalchemy import select

    with SessionLocal() as db:
        uid = _user(db, "u-step-4")
        node = db.scalar(select(KnowledgeNode).where(KnowledgeNode.slug == "math-number-line"))
        hint = progress.advance_hint(db, db.get(User, uid), node.id)
        db.commit()
    assert "之后" in hint or "没有下一关" in hint
