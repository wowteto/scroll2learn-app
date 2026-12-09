import asyncio
import json

from app.services import ai


async def main() -> None:
    result = await ai.chat("title", [{"role": "user", "content": "只回复 OK 两个字母"}])
    print(
        json.dumps(
            {
                "success": result.success,
                "provider": result.provider,
                "model": result.model,
                "latency_ms": result.latency_ms,
                "tokens_in": result.tokens_in,
                "tokens_out": result.tokens_out,
                "cost_usd": result.cost_usd,
                "error": result.error,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
