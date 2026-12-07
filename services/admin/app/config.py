from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Knowledge Platform Admin API"
    env: str = "dev"
    version: str = "1.0.0"

    database_url: str = "postgresql+psycopg://platform:platform@127.0.0.1:5432/platform_admin"
    redis_url: str = "redis://127.0.0.1:6379/0"
    cache_enabled: bool = True
    cache_ttl: int = 60

    jwt_secret: str = "dev-secret-change-me-please-32-bytes-minimum"
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "ai-knowledge-platform"
    jwt_audience: str = "knowledge-platform"
    access_token_expire_minutes: int = 120

    # 文档发布后同步到 RAG；RAG 不可用时文档仍保存，标记 failed 可重试。
    # bge-m3 冷启动可能超过 20s，默认给 60s，避免首次发布被误判为失败。
    rag_base_url: str = "http://127.0.0.1:8000"
    rag_service_token: str = "dev-rag-service-token-change-me"
    rag_sync_timeout: float = 60.0

    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ]
    page_size_default: int = 10
    page_size_max: int = 100

    seed_admin_username: str = "admin"
    seed_admin_password: str = "admin123"
    seed_admin_email: str = "admin@example.com"


settings = Settings()
