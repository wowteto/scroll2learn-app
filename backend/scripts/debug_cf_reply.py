import asyncio
import json
import os

os.environ["DATABASE_URL"] = "sqlite:///./cf_debug.db"
os.environ["AI_PROVIDER"] = "cloudflare"
os.environ["JWT_SECRET"] = "cf-debug-only"

from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402
from app.models import AIPersona, Post  # noqa: E402
from app.database import Base  # noqa: E402
from app.services import ai  # noqa: E402
from app.services.prompts import get_prompt, render_template  # noqa: E402
from app.seed_data import NODES  # noqa: E402
from app.services.seed import seed_database  # noqa: E402


async def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db)
        post = db.scalar(select(Post).where(Post.status == "published").order_by(Post.published_at.desc()).limit(1))
        personas = list(db.scalars(select(AIPersona).where(AIPersona.enabled.is_(True))).all())
        prompt = get_prompt(db, "comment_reply")
        variables = {
            "post_title": post.title,
            "post_summary": post.summary,
            "core_points": "；".join(str(item) for item in (post.core_points or [])),
            "sources": "以帖子来源为准，不得新增来源",
            "user_comment": "@阿疑 用一句话解释这篇的核心，并举一个反例。",
            "personas": "、".join(f"{p.key}={p.name}" for p in personas[:4]),
            "tone": "轻松但严谨",
            "persona_memory": "暂无长期记忆",
            "persona_relationships": "暂无 AI 之间的讨论关系",
        }
        system = render_template(prompt.body, variables)
        messages = [
            {"role": "system", "content": "你是刷学的 AI 讨论引擎，只能输出 JSON。"},
            {"role": "user", "content": system + f"\n\n帖子：{post.title}\n用户评论：@阿疑 用一句话解释这篇的核心，并举一个反例。"},
        ]
        result = await ai.chat("debate", messages, json_mode=True)
        print(
            json.dumps(
                {
                    "success": result.success,
                    "provider": result.provider,
                    "model": result.model,
                    "error": result.error,
                    "text": result.text[:4000],
                },
                ensure_ascii=False,
                indent=2,
            )
        )


asyncio.run(main())
