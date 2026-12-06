"""问答接口：SSE 流式输出。"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.auth import CurrentUser, require_permission
from app.models.schemas import ChatRequest
from app.routers.deps import get_chat_service
from app.services.chat_service import ChatService

router = APIRouter(prefix="/api", tags=["chat"])

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",      # 关掉 nginx 缓冲，否则流式会被攒成一次性返回
}


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/chat")
async def chat(
    req: ChatRequest,
    current_user: CurrentUser = Depends(require_permission("chat:use")),
    svc: ChatService = Depends(get_chat_service),
):
    async def gen():
        async for event, payload in svc.stream(
            req, current_user.id, current_user.permissions, current_user.is_superuser
        ):
            yield _sse(event, payload)

    return StreamingResponse(gen(), media_type="text/event-stream", headers=SSE_HEADERS)
