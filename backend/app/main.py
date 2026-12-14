from __future__ import annotations

import json
import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import Base, SessionLocal, engine, ensure_sqlite_columns, get_db
from app.routers import admin as admin_router
from app.routers import ai as ai_router
from app.routers import auth as auth_router
from app.routers import content as content_router
from app.routers import feed as feed_router
from app.routers import learning as learning_router
from app.routers import materials as materials_router
from app.routers import memory as memory_router
from app.routers import notifications as notifications_router
from app.routers import packs as packs_router
from app.routers import posts as posts_router
from app.routers import topic as topic_router
from app.routers import providers as providers_router
from app.services.ai import resolve_provider
from app.services.seed import seed_database

settings = get_settings()
logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("shuaxue")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_sqlite_columns()
    with SessionLocal() as db:
        summary = seed_database(db)
    logger.info(json.dumps({"event": "startup", "seed": summary, "database": settings.database_url.split("://")[0]}))
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
    docs_url=f"{settings.api_prefix}/docs",
    openapi_url=f"{settings.api_prefix}/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """校验失败时不要回显提交的值：设置页提交的是 API Key，422 默认会带上 input。"""
    errors = [
        {"loc": list(item.get("loc", [])), "msg": str(item.get("msg", "")), "type": str(item.get("type", ""))}
        for item in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception(
            json.dumps(
                {
                    "event": "request_error",
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                },
                ensure_ascii=False,
            )
        )
        return JSONResponse(status_code=500, content={"detail": "服务器内部错误", "request_id": request_id})
    duration_ms = int((time.perf_counter() - start) * 1000)
    response.headers["X-Request-ID"] = request_id
    logger.info(
        json.dumps(
            {
                "event": "request",
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": duration_ms,
            },
            ensure_ascii=False,
        )
    )
    return response


api = APIRouter()
api.include_router(auth_router.router)
api.include_router(feed_router.router)
api.include_router(content_router.router)
api.include_router(posts_router.router)
api.include_router(topic_router.router)
api.include_router(learning_router.router)
api.include_router(materials_router.router)
api.include_router(memory_router.router)
api.include_router(notifications_router.router)
api.include_router(admin_router.router)
api.include_router(ai_router.router)
api.include_router(providers_router.router)
api.include_router(packs_router.router)


@api.get("/health", tags=["ops"])
def health(db: Session = Depends(get_db)) -> dict:
    db.execute(text("SELECT 1"))
    provider = resolve_provider()
    return {
        "status": "ok",
        "database": settings.database_url.split("://")[0],
        "rls": "postgres-only" if not settings.is_sqlite else "sqlite-no-rls",
        "ai": {
            "provider": provider.name,
            "model": provider.model,
            "offline": provider.offline,
            "note": provider.note,
            "daily_budget_usd": settings.ai_daily_budget_usd,
        },
    }


app.include_router(api, prefix=settings.api_prefix)


@app.get("/", include_in_schema=False)
def root() -> dict:
    return {
        "name": "刷学 Scroll2Learn API",
        "docs": f"{settings.api_prefix}/docs",
        "health": f"{settings.api_prefix}/health",
    }


@app.get("/health", include_in_schema=False)
def root_health() -> dict:
    """Alias for simple container/proxy probes."""
    return {"status": "ok", "health": f"{settings.api_prefix}/health"}
