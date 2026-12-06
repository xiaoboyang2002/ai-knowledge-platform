"""内部文档同步接口：只接受 admin 的服务令牌，不暴露给公网。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.models.schemas import InternalDocumentResult, InternalDocumentUpsert
from app.routers import deps
from app.service_auth import require_service_token

router = APIRouter(
    prefix="/internal",
    tags=["internal"],
    dependencies=[Depends(require_service_token)],
)


@router.put("/documents/{document_id}", response_model=InternalDocumentResult)
def upsert_document(document_id: int, body: InternalDocumentUpsert):
    if body.document_id != document_id:
        raise HTTPException(422, "document_id 与路径不一致")
    result = deps.get_ingest().upsert_text(
        document_id=document_id,
        title=body.title,
        content=body.content,
        category=body.category,
        status=body.status,
        version=body.version,
        visibility=body.visibility,
    )
    return InternalDocumentResult(**result)


@router.delete("/documents/{document_id}", response_model=InternalDocumentResult)
def delete_document(document_id: int):
    return InternalDocumentResult(**deps.get_ingest().delete_document(document_id))
