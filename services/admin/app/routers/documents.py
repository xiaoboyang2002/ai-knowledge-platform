from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.dependencies import has_permission, require_permission
from app.models import User
from app.schemas import DocumentCreate, DocumentOut, DocumentUpdate, Page, ReindexResult
from app.services.document_service import DocumentService
from app.services.rag_sync import RagSyncError

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("", response_model=Page[DocumentOut], summary="文档列表（分页/搜索/过滤）")
def list_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(settings.page_size_default, ge=1, le=settings.page_size_max),
    search: str | None = Query(default=None, max_length=100),
    category: str | None = Query(default=None, max_length=50),
    status_value: Literal["draft", "published"] | None = Query(default=None, alias="status"),
    current_user: User = Depends(require_permission("document:read")),
    db: Session = Depends(get_db),
):
    can_manage = has_permission(current_user, "document:write")
    if status_value == "draft" and not can_manage:
        raise HTTPException(status_code=403, detail="缺少权限：document:write")
    return DocumentService(db).list(
        page,
        page_size,
        search,
        category,
        status_value,
        include_drafts=can_manage,
    )


@router.post("", response_model=DocumentOut, status_code=201, summary="新建文档")
def create_document(
    payload: DocumentCreate,
    current_user: User = Depends(require_permission("document:write")),
    db: Session = Depends(get_db),
):
    return DocumentService(db).create(payload, current_user)


@router.post("/reindex", response_model=ReindexResult, summary="重建全部文档索引")
def reindex_all(
    _: User = Depends(require_permission("document:write")),
    db: Session = Depends(get_db),
):
    return DocumentService(db).reindex_all()


@router.get("/{document_id}", response_model=DocumentOut, summary="文档详情")
def get_document(
    document_id: int,
    current_user: User = Depends(require_permission("document:read")),
    db: Session = Depends(get_db),
):
    return DocumentService(db).get_out_or_404(
        document_id,
        include_drafts=has_permission(current_user, "document:write"),
    )


@router.patch("/{document_id}", response_model=DocumentOut, summary="更新文档")
def update_document(
    document_id: int,
    payload: DocumentUpdate,
    _: User = Depends(require_permission("document:write")),
    db: Session = Depends(get_db),
):
    service = DocumentService(db)
    document = service.get_model_or_404(document_id)
    return service.update(document, payload)


@router.post("/{document_id}/publish", response_model=DocumentOut, summary="发布文档")
def publish_document(
    document_id: int,
    _: User = Depends(require_permission("document:write")),
    db: Session = Depends(get_db),
):
    service = DocumentService(db)
    return service.publish(service.get_model_or_404(document_id))


@router.post("/{document_id}/unpublish", response_model=DocumentOut, summary="下架文档")
def unpublish_document(
    document_id: int,
    _: User = Depends(require_permission("document:write")),
    db: Session = Depends(get_db),
):
    service = DocumentService(db)
    return service.unpublish(service.get_model_or_404(document_id))


@router.post("/{document_id}/reindex", response_model=DocumentOut, summary="重建单篇索引")
def reindex_document(
    document_id: int,
    _: User = Depends(require_permission("document:write")),
    db: Session = Depends(get_db),
):
    service = DocumentService(db)
    document = service.get_model_or_404(document_id)
    service.reindex(document)
    return service.get_out_or_404(document_id)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除文档")
def delete_document(
    document_id: int,
    _: User = Depends(require_permission("document:write")),
    db: Session = Depends(get_db),
):
    service = DocumentService(db)
    document = service.get_model_or_404(document_id)
    try:
        service.delete(document)
    except RagSyncError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
