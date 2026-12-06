"""admin -> rag 的文档同步客户端。"""
from __future__ import annotations

from typing import TYPE_CHECKING

import httpx

from app.config import settings

if TYPE_CHECKING:
    from app.models import Document


class RagSyncError(RuntimeError):
    pass


class RagSyncClient:
    def __init__(
        self,
        base_url: str | None = None,
        token: str | None = None,
        timeout: float | None = None,
    ):
        self.base_url = (base_url or settings.rag_base_url).rstrip("/")
        self.token = token if token is not None else settings.rag_service_token
        self.timeout = timeout or settings.rag_sync_timeout

    @property
    def headers(self) -> dict[str, str]:
        return {"X-Service-Token": self.token}

    def upsert(self, document: "Document") -> None:
        payload = {
            "document_id": document.id,
            "title": document.title,
            "content": document.content,
            "category": document.category,
            "status": document.status,
            "version": document.version,
            "visibility": "authenticated",
            "owner_id": document.owner_id,
        }
        try:
            response = httpx.put(
                f"{self.base_url}/internal/documents/{document.id}",
                json=payload,
                headers=self.headers,
                timeout=self.timeout,
            )
        except httpx.HTTPError as exc:
            raise RagSyncError(f"RAG 不可用：{exc}") from exc
        if response.status_code >= 400:
            raise RagSyncError(
                f"RAG 同步失败 {response.status_code}: {response.text[:300]}"
            )

    def delete(self, document_id: int) -> None:
        try:
            response = httpx.delete(
                f"{self.base_url}/internal/documents/{document_id}",
                headers=self.headers,
                timeout=self.timeout,
            )
        except httpx.HTTPError as exc:
            raise RagSyncError(f"RAG 不可用：{exc}") from exc
        if response.status_code >= 400:
            raise RagSyncError(
                f"RAG 删除失败 {response.status_code}: {response.text[:300]}"
            )
