"""Recompute embeddings for existing memory events.

Usage:
    python scripts/backfill_embeddings.py            # 用当前 Provider 重算
    python scripts/backfill_embeddings.py --dry-run  # 只统计，不写库

Reads AI_EMBEDDING_MODEL from the backend environment. Without a model it keeps the
local hash vectors, so the script is safe to run offline.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.database import SessionLocal
from app.models import MemoryEvent
from app.services import memory


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="只统计，不写库")
    parser.add_argument("--limit", type=int, default=0, help="最多处理多少条（0 = 全部）")
    args = parser.parse_args()

    with SessionLocal() as db:
        rows = list(db.scalars(select(MemoryEvent).order_by(MemoryEvent.created_at)).all())
        if args.limit > 0:
            rows = rows[: args.limit]
        changed = unchanged = 0
        models: dict[str, int] = {}
        for row in rows:
            vector, model = memory.embed_with_model(row.summary)
            if row.embedding == vector and row.embedding_model == model:
                unchanged += 1
            else:
                if not args.dry_run:
                    row.embedding = vector
                    row.embedding_model = model
                changed += 1
            models[model] = models.get(model, 0) + 1
        if not args.dry_run:
            db.commit()
        print(f"events={len(rows)} changed={changed} unchanged={unchanged} dry_run={args.dry_run}")
        for name, count in models.items():
            print(f"  {name}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
