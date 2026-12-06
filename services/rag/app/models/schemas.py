"""Pydantic 请求/响应模型。"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


# ---------- ingest ----------
class IngestRequest(BaseModel):
    paths: list[str] | None = Field(
        default=None, description="要解析的文件/目录，留空则使用 CORPUS_DIR"
    )
    reset: bool = Field(default=False, description="是否清空向量库后重建")


class DocumentOut(BaseModel):
    doc_id: str
    title: str
    source: str
    n_chunks: int
    chars: int
    ingested_at: str
    document_id: int | None = None
    version: int = 1
    status: str = "published"
    category: str | None = None
    visibility: str = "authenticated"


class IngestResponse(BaseModel):
    documents: int
    chunks: int
    seconds: float
    docs: list[DocumentOut]


class InternalDocumentUpsert(BaseModel):
    document_id: int
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    category: str = Field(default="general", max_length=50)
    status: Literal["draft", "published"] = "published"
    version: int = Field(default=1, ge=1)
    visibility: str = Field(default="authenticated", max_length=30)
    owner_id: int | None = None


class InternalDocumentResult(BaseModel):
    document_id: int
    doc_id: str
    chunks: int = 0
    status: str = "deleted"
    deleted: bool = False


class StatsOut(BaseModel):
    documents: int
    chunks: int
    total_chars: int
    ollama_ok: bool
    embed_model: str
    llm_model: str


# ---------- chat ----------
class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    session_id: str = Field(default="default")
    mode: Literal["rag", "no_rag"] = "rag"
    rerank: bool = True
    use_agent: bool = Field(default=False, description="是否启用工具调用（查库/调接口/记忆）")
    top_k: int | None = None


class SourceItem(BaseModel):
    idx: int
    source: str
    title: str
    score: float
    snippet: str
    document_id: int | None = None
    version: int | None = None
    category: str | None = None


class ChatAnswer(BaseModel):
    question: str
    answer: str
    mode: str
    rerank: bool
    sources: list[SourceItem]
    tool_calls: list[dict]
    latency_ms: float
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))


class SessionOut(BaseModel):
    session_id: str
    n_messages: int
    last_active: str
