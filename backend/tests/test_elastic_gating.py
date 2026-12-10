from __future__ import annotations

from sqlalchemy import select

from app.models import KnowledgeNode, User, UserProfile
from app.services import learning


def _setup(db, uid="u-elastic"):
    db.add(User(id=uid, handle=uid, account_type="anonymous", is_anonymous=True))
    db.flush()
    from app.routers.auth import ensure_user_bundle

    ensure_user_bundle(db, db.get(User, uid))
    node = KnowledgeNode(
        slug="elastic-node",
        name="弹性节点",
        domain="测试",
        summary="elastic",
        difficulty=1,
        quiz={"tiers": [
            {"question": "2+2=?", "options": ["3", "4", "5"], "answer": 1, "explanation": "2+2=4"},
            {"question": "3+3=?", "options": ["5", "6", "7"], "answer": 1, "explanation": "3+3=6"},
        ]},
        status="published",
    )
    db.add(node)
    db.flush()
    return db.get(User, uid), db.get(UserProfile, uid), node


def test_wrong_answer_returns_reason_and_hint(client):
    from app.database import SessionLocal

    with SessionLocal() as db:
        user, profile, node = _setup(db, "u-elastic-1")
        result = learning.grade_quiz(db, user, profile, node, [0], None, level=1)
        db.commit()
    assert result["correct"] is False
    assert "正确选项" in result["wrong_reason"]
    assert result["retry_hint"]
    assert result["consecutive_wrong"] == 1
    assert result["support"] is None


def test_second_wrong_offers_support(client):
    from app.database import SessionLocal

    with SessionLocal() as db:
        user, profile, node = _setup(db, "u-elastic-2")
        learning.grade_quiz(db, user, profile, node, [0], None, level=1)
        result = learning.grade_quiz(db, user, profile, node, [0], None, level=1)
        db.commit()
    assert result["consecutive_wrong"] == 2
    assert result["support"] is not None
    assert result["support"]["reason"]
    assert result["easier_level"] == 1


def test_correct_clears_support(client):
    from app.database import SessionLocal

    with SessionLocal() as db:
        user, profile, node = _setup(db, "u-elastic-3")
        learning.grade_quiz(db, user, profile, node, [0], None, level=1)
        result = learning.grade_quiz(db, user, profile, node, [1], None, level=1)
        db.commit()
    assert result["correct"] is True
    assert result["support"] is None
    assert result["next_level"] == 2
