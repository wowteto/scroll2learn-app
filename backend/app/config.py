from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime configuration. Secrets live only in backend env vars."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "刷学 API"
    environment: str = "development"
    api_prefix: str = "/api"

    database_url: str = f"sqlite:///{BASE_DIR / 'shuaxue.db'}"
    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_days: int = 30

    admin_token: str = "dev-admin-token"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001"

    # AI provider selection. "auto" picks a configured cloud provider or offline.
    ai_provider: str = "auto"
    ai_base_url: str = ""
    ai_api_key: str = ""
    ai_model: str = ""
    ai_timeout_seconds: float = 45.0
    ai_max_retries: int = 1
    ai_reasoning_effort: str = "low"
    # 真实 embedding 模型（留空 = 用本地哈希向量）；Ollama 例如 nomic-embed-text
    ai_embedding_model: str = ""
    # 本地 embedding 服务（Ollama）；留空 = http://127.0.0.1:11434
    ai_embedding_base_url: str = ""
    # 单次请求的提示词预算（估算 token）：超了就截断，避免上游 400 / 卡死
    ai_prompt_budget_tokens: int = 6000
    ai_message_max_chars: int = 4000
    ai_daily_budget_usd: float = 2.0
    ai_task_models: str = ""
    ai_prices: str = ""

    cf_account_id: str = ""
    cf_api_token: str = ""
    cf_model: str = "@cf/meta/llama-3.1-8b-instruct"

    # 本地自带 Key（BYO）配置文件；相对路径以 backend/ 为基准，自动加 .gitignore
    local_config_path: str = "local_config.json"
    # 首次启动是否导入示例卡片（默认关闭：内容由 AI 生成）
    seed_posts: bool = False
    # 允许远程（隧道/公网）直接设置 Provider；仅用于个人测试
    allow_remote_setup: bool = True

    search_provider: str = "wikipedia"
    search_api_key: str = ""
    tinyfish_api_key: str = ""

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_tls: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


def parse_json_env(raw: str, default: dict) -> dict:
    if not raw.strip():
        return default
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else default
    except json.JSONDecodeError:
        return default
