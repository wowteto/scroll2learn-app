from __future__ import annotations

import pytest
from sqlalchemy import select

from app.models import KnowledgeNode, User
from app.services import learning


def _user(db, uid):
    db.add(User(id=uid, handle=uid, account_type="anonymous", is_anonymous=True))
    db.flush()
    from app.routers.auth import ensure_user_bundle

    ensure_user_bundle(db, db.get(User, uid))
    return uid


def _node_with_tiers(db):
    node = KnowledgeNode(
        slug="tier-test-node",
        name="分层测试节点",
        domain="测试",
        summary="tier test",
        difficulty=1,
        quiz={
            "tiers": [
                {"question": "1+1=?", "options": ["1", "2", "3"], "answer": 1, "explanation": "基础"},
                {"question": "2+2=?", "options": ["3", "4", "5"], "answer": 1, "explanation": "变式"},
                {"question": "3*2=?", "options": ["5", "6", "7"], "answer": 1, "explanation": "应用"},
            ]
        },
        status="published",
    )
    db.add(node)
    db.flush()
    return node


def test_quiz_tiers_normalizes_legacy_flat_quiz(client):
    from app.database import SessionLocal

    with SessionLocal() as db:
        node = KnowledgeNode(
            slug="legacy-flat-node",
            name="旧格式节点",
            domain="测试",
            summary="legacy",
            difficulty=1,
            quiz={"question": "1+1=?", "options": ["1", "2"], "answer": 1, "explanation": "等于 2"},
            status="published",
        )
        db.add(node)
        db.flush()
        tiers = learning.quiz_tiers(node)
        db.rollback()
    assert len(tiers) == 1
    assert tiers[0]["level"] == 1


def test_quiz_tiers_returns_three_levels(client):
    from app.database import SessionLocal

    with SessionLocal() as db:
        node = _node_with_tiers(db)
        tiers = learning.quiz_tiers(node)
        db.commit()
    assert [tier["level"] for tier in tiers] == [1, 2, 3]
    assert "1+1" in tiers[0]["question"]


def test_level_two_gives_more_mastery_and_marks_next(client):
    from app.database import SessionLocal

    with SessionLocal() as db:
        uid = _user(db, "u-tier-1")
        node = _node_with_tiers(db)
        from app.models import UserProfile

        profile = db.get(UserProfile, uid)
        result = learning.grade_quiz(db, db.get(User, uid), profile, node, [1], None, level=2)
        db.commit()
    assert result["correct"] is True
    assert result["level"] == 2
    assert result["next_level"] == 3
    assert result["mastery"]["score"] == 10


def test_level_one_mastery_is_eight(client):
    from app.database import SessionLocal

    with SessionLocal() as db:
        uid = _user(db, "u-tier-2")
        node = _node_with_tiers(db)
        from app.models import UserProfile

        profile = db.get(UserProfile, uid)
        result = learning.grade_quiz(db, db.get(User, uid), profile, node, [1], None, level=1)
        db.commit()
    assert result["mastery"]["score"] == 8
    assert result["next_level"] == 2


def test_quiz_api_accepts_level(client):
    from app.database import SessionLocal

    with SessionLocal() as db:
        node = _node_with_tiers(db)
        node_id = node.id
        db.commit()

    headers = {"Authorization": f"Bearer {client.post('/api/auth/anonymous').json()['access_token']}"}
    body = client.post("/api/learning/quiz", headers=headers, json={"node_id": node_id, "answers": [1], "level": 2})
    assert body.status_code == 200
    payload = body.json()
    assert payload["level"] == 2
    assert payload["next_level"] == 3


def test_quiz_level_out_of_range_is_rejected(client):
    headers = {"Authorization": f"Bearer {client.post('/api/auth/anonymous').json()['access_token']}"}
    response = client.post("/api/learning/quiz", headers=headers, json={"node_id": "x", "answers": [0], "level": 9})
    assert response.status_code == 422
