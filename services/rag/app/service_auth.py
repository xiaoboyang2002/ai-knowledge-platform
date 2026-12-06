"""内部服务鉴权：rag 只接受 chat 携带的 X-Service-Token。"""
from __future__ import annotations

import secrets

from fastapi import Header, HTTPException, status

from app.config import settings


def require_service_token(
    x_service_token: str | None = Header(default=None, alias="X-Service-Token"),
) -> None:
    expected = settings.rag_service_token
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAG_SERVICE_TOKEN 未配置",
        )
    if not x_service_token or not secrets.compare_digest(x_service_token, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的服务令牌",
        )
