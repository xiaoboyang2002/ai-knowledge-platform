"""依赖注入：测试里可以覆盖 get_chat_service。"""
from __future__ import annotations

from app.services.chat_service import ChatService


def get_chat_service() -> ChatService:
    return ChatService()
