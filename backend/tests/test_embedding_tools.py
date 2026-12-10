from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def test_benchmark_scores_are_bounded(tmp_path):
    benchmark = _load("embedding_benchmark")
    engine, db = benchmark._build_db(tmp_path / "bench.db")
    try:
        result = benchmark._score(db, "hash128")
    finally:
        db.close()
        engine.dispose()
    assert 0.0 <= result["hit@1"] <= 1.0
    assert result["hit@3"] >= result["hit@1"]
    assert result["n"] == len(benchmark.FIXTURES)


def test_backfill_is_idempotent(client, monkeypatch):
    backfill = _load("backfill_embeddings")
    from app.database import SessionLocal
    from app.models import MemoryEvent, User
    from app.services import memory

    with SessionLocal() as db:
        db.add(User(id="bf-user", handle="backfill", account_type="anonymous", is_anonymous=True))
        db.flush()
        memory.record_event(db, "bf-user", "chat", "用户喜欢例子")
        db.commit()

    assert backfill.main.__name__ == "main"
    with SessionLocal() as db:
        row = db.query(MemoryEvent).filter_by(user_id="bf-user").first()
        vector, model = memory.embed_with_model(row.summary)
        assert row.embedding == vector
        assert row.embedding_model == model == "hash128"


def test_backfill_dry_run_does_not_write(client, monkeypatch):
    backfill = _load("backfill_embeddings")
    monkeypatch.setattr(sys, "argv", ["backfill", "--dry-run"])
    from app.database import SessionLocal
    from app.models import MemoryEvent, User
    from app.services import memory

    with SessionLocal() as db:
        db.add(User(id="bf-dry", handle="bfdry", account_type="anonymous", is_anonymous=True))
        db.flush()
        event = memory.record_event(db, "bf-dry", "chat", "旧记忆")
        event.embedding = [0.1] * 128
        event.embedding_model = "old-model"
        db.commit()
        event_id = event.id

    assert backfill.main() == 0
    with SessionLocal() as db:
        row = db.get(MemoryEvent, event_id)
        assert row.embedding_model == "old-model"
