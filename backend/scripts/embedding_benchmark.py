"""Compare retrieval quality: local hash vectors vs a real embedding model.

Creates a throwaway SQLite database, inserts labelled memories whose wording differs
from the queries (synonyms), then measures hit@1 / hit@3 for each mode.

Usage:
    python scripts/embedding_benchmark.py
    # 要先在环境里设置 AI_EMBEDDING_MODEL 才会跑真实模型；否则只测哈希基线

Never touches the app database.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models import Base, MemoryEvent, User
from app.services import memory

# (query, 期望命中的关键词, 记忆摘要) —— 摘要故意用同义/不同措辞
FIXTURES = [
    ("我老是学了就忘", "忘", "用户抱怨记忆不牢，复习间隔太长"),
    ("能不能少点公式", "公式", "用户希望多用生活例子，不喜欢推导"),
    ("想看动画解说", "动画", "用户更喜欢可视化与视频讲解"),
    ("下周要考这个", "考试", "用户提到刷题和分数压力"),
    ("概率的期望是啥", "期望", "用户想知道长期平均值和单次结果的区别"),
    ("我怕数学", "数学", "用户对计算和统计有焦虑"),
    ("想学写代码", "代码", "用户想练习编程和函数"),
    ("免疫系统怎么工作", "免疫", "用户问过细胞和抗体"),
    ("为什么会焦虑", "焦虑", "用户关心情绪和动机"),
    ("帮我复习旧知识", "复习", "用户要求安排间隔复习计划"),
]


def _build_db(path: str):
    engine = create_engine(f"sqlite:///{path}")
    Base.metadata.create_all(bind=engine)
    db = Session(engine)
    db.add(User(id="bench-user", handle="bench", account_type="anonymous", is_anonymous=True))
    db.flush()
    for _, _, summary in FIXTURES:
        memory.record_event(db, "bench-user", "chat", summary, source="benchmark")
    db.commit()
    return engine, db


def _score(db: Session, model_label: str) -> dict:
    hit1 = hit3 = 0
    for query, keyword, _ in FIXTURES:
        hits = memory.retrieve(db, "bench-user", query, limit=3)
        top = hits[0]["summary"] if hits else ""
        if keyword in top:
            hit1 += 1
        if any(keyword in item["summary"] for item in hits):
            hit3 += 1
    total = len(FIXTURES)
    return {
        "model": model_label,
        "hit@1": round(hit1 / total, 3),
        "hit@3": round(hit3 / total, 3),
        "n": total,
    }


def main() -> int:
    configured = (os.environ.get("AI_EMBEDDING_MODEL") or "").strip()
    results = []
    for label, model in (("hash128", ""), (f"remote:{configured}", configured)):
        if label.startswith("remote") and not configured:
            continue
        os.environ["AI_EMBEDDING_MODEL"] = model
        with tempfile.TemporaryDirectory() as tmp:
            engine, db = _build_db(Path(tmp) / "bench.db")
            try:
                if model:
                    # 用真实模型重建记忆
                    db.query(MemoryEvent).delete()
                    for _, _, summary in FIXTURES:
                        memory.record_event(db, "bench-user", "chat", summary, source="benchmark")
                    db.commit()
                results.append(_score(db, label))
            finally:
                db.close()
                engine.dispose()

    print("| 模式 | hit@1 | hit@3 | 样本 |")
    print("|---|---|---|---|")
    for item in results:
        print(f"| {item['model']} | {item['hit@1']} | {item['hit@3']} | {item['n']} |")
    if not configured:
        print("\n未设置 AI_EMBEDDING_MODEL：只测了哈希基线。配置 Ollama/OpenAI embedding 后再跑一次。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
