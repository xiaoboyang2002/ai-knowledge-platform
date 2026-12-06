"""健康检查与前端初始化需要的元信息。"""
from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import func, select

from app.config import settings
from app.db import SessionLocal
from app.models.orm import Conversation, Message
from app.models.schemas import MetaOut
from app.services.kb_client import KBClient
from app.services.ollama_client import OllamaClient

router = APIRouter(prefix="/api", tags=["meta"])


@router.get("/health")
async def health():
    ollama = OllamaClient()
    kb = KBClient()
    with SessionLocal() as db:
        conversations = db.scalar(select(func.count(Conversation.id))) or 0
        messages = db.scalar(select(func.count(Message.id))) or 0
    return {
        "status": "ok",
        "ollama": await ollama.ping(),
        "kb": await kb.ping(),
        "conversations": conversations,
        "messages": messages,
        "model": settings.llm_model,
    }


@router.get("/meta", response_model=MetaOut)
async def meta():
    try:
        models = await OllamaClient().list_models()
    except Exception:                     # noqa: BLE001  Ollama 没起来也要能开前端
        models = []
    return MetaOut(model=settings.llm_model, models=models, kb_base_url=settings.kb_base_url)
