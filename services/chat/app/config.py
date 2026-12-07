"""应用配置：pydantic-settings 从 backend/.env 读取。"""
from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Chat"
    env: str = "dev"

    # ---- 统一认证（与 admin 相同）----
    jwt_secret: str = "dev-secret-change-me-please-32-bytes-minimum"
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "ai-knowledge-platform"
    jwt_audience: str = "knowledge-platform"

    # ---- LLM（本地 Ollama）----
    ollama_base_url: str = "http://localhost:11434"
    llm_model: str = "qwen3.5:9b"
    llm_temperature: float = 0.7
    llm_max_tokens: int = 1024
    llm_think: bool = False          # qwen3.x 默认思考模式会把 token 预算耗在 thinking 上
    request_timeout: float = 300.0

    # ---- 知识库模式：转发 RAG /chat ----
    kb_base_url: str = "http://127.0.0.1:8000"
    kb_rerank: bool = True
    kb_timeout: float = 300.0
    rag_service_token: str = "dev-rag-service-token-change-me"

    # ---- 存储 ----
    database_url: str = "postgresql+psycopg://platform:platform@127.0.0.1:5432/platform_chat"

    # ---- 其他 ----
    log_dir: str = "data/logs"
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    max_context_messages: int = 20
    history_char_limit: int = 6000


settings = Settings()
