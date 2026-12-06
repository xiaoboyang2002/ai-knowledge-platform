"""API 请求 / 响应模型。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ConversationCreate(BaseModel):
    title: str = Field(default="新会话", max_length=200)
    model: str | None = None
    use_kb: bool = False


class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    model: str | None = None
    use_kb: bool | None = None


class ConversationOut(BaseModel):
    id: str
    title: str
    model: str
    use_kb: bool
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    sources: list[Any] | None = None
    model: str | None = None
    latency_ms: int | None = None
    first_token_ms: int | None = None
    stopped: bool = False
    created_at: datetime


class ChatRequest(BaseModel):
    conversation_id: str | None = None          # 为空则新建会话
    content: str = ""                           # regenerate 时可不传
    model: str | None = None
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_tokens: int | None = Field(default=None, ge=128, le=4096)
    use_kb: bool | None = None
    regenerate: bool = False                    # 重答最后一条用户消息，不新增消息
    edit_message_id: str | None = None          # 编辑某条用户消息：删除它及其之后的消息再重发


class MetaOut(BaseModel):
    model: str
    models: list[str] = []
    kb_base_url: str
