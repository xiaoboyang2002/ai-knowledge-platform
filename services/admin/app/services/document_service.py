from __future__ import annotations

from sqlalchemy.orm import Session

from app.cache import cache
from app.config import settings
from app.errors import Forbidden, NotFound
from app.models import Document, User, utcnow
from app.repositories.document_repo import DocumentRepository
from app.schemas import DocumentCreate, DocumentOut, DocumentUpdate, Page, ReindexResult
from app.services.rag_sync import RagSyncClient, RagSyncError


class DocumentService:
    def __init__(self, db: Session, sync: RagSyncClient | None = None):
        self.db = db
        self.documents = DocumentRepository(db)
        self.sync = sync or RagSyncClient()

    # ---------- 查询 ----------
    def list(
        self,
        page: int,
        page_size: int,
        search: str | None = None,
        category: str | None = None,
        status: str | None = None,
        include_drafts: bool = True,
    ) -> Page[DocumentOut]:
        scope = "all" if include_drafts else "published"
        key = (
            f"documents:list:{scope}:{page}:{page_size}:"
            f"{search or ''}:{category or ''}:{status or ''}"
        )
        cached = cache.get_json(key)
        if cached is not None:
            return Page[DocumentOut].model_validate(cached)

        items, total = self.documents.list(
            page, page_size, search, category, status, published_only=not include_drafts
        )
        result = Page[DocumentOut](
            items=[DocumentOut.model_validate(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
        )
        cache.set_json(key, result.model_dump(), ttl=settings.cache_ttl)
        return result

    def get_model_or_404(self, document_id: int) -> Document:
        document = self.documents.get(document_id)
        if document is None:
            raise NotFound("文档不存在")
        return document

    def get_out_or_404(
        self, document_id: int, include_drafts: bool = True
    ) -> DocumentOut:
        scope = "all" if include_drafts else "published"
        key = f"documents:item:{scope}:{document_id}"
        cached = cache.get_json(key)
        if cached is not None:
            return DocumentOut.model_validate(cached)

        document = self.get_model_or_404(document_id)
        if not include_drafts and document.status != "published":
            raise Forbidden("无权查看草稿文档")
        result = DocumentOut.model_validate(document)
        cache.set_json(key, result.model_dump(), ttl=settings.cache_ttl)
        return result

    # ---------- 写操作 ----------
    def create(self, payload: DocumentCreate, owner: User) -> Document:
        document = Document(
            title=payload.title,
            content=payload.content,
            category=payload.category,
            status=payload.status,
            version=1,
            index_status="pending" if payload.status == "published" else "not_indexed",
            owner_id=owner.id,
        )
        self.documents.add(document)
        self.db.commit()
        self.db.refresh(document)
        if document.status == "published":
            self._sync_published(document)
        self._clear_cache()
        return document

    def update(self, document: Document, payload: DocumentUpdate) -> Document:
        old_status = document.status
        data = payload.model_dump(exclude_unset=True)
        content_changed = any(
            field in data and getattr(document, field) != data[field]
            for field in ("title", "content", "category")
        )
        for field, value in data.items():
            setattr(document, field, value)
        if content_changed:
            document.version += 1

        if document.status == "published":
            document.index_status = "pending"
            document.indexed_at = None
        elif old_status != "published":
            document.index_status = "not_indexed"
        document.index_error = None
        self.db.commit()
        self.db.refresh(document)

        if document.status == "published":
            self._sync_published(document)
        elif old_status == "published":
            self._remove_index(document)
        self._clear_cache()
        return document

    def publish(self, document: Document) -> Document:
        document.status = "published"
        document.index_status = "pending"
        document.indexed_at = None
        document.index_error = None
        self.db.commit()
        self.db.refresh(document)
        self._sync_published(document)
        self._clear_cache()
        return document

    def unpublish(self, document: Document) -> Document:
        document.status = "draft"
        self.db.commit()
        self.db.refresh(document)
        self._remove_index(document)
        self._clear_cache()
        return document

    def reindex(self, document: Document) -> bool:
        if document.status == "published":
            ok = self._sync_published(document)
        else:
            ok = self._remove_index(document)
        self._clear_cache()
        return ok

    def reindex_all(self) -> ReindexResult:
        documents = self.documents.list_all()
        indexed = removed = failed = 0
        for document in documents:
            if document.status == "published":
                if self._sync_published(document):
                    indexed += 1
                else:
                    failed += 1
            elif document.index_status != "not_indexed":
                if self._remove_index(document):
                    removed += 1
                else:
                    failed += 1
        self._clear_cache()
        return ReindexResult(
            total=len(documents), indexed=indexed, removed=removed, failed=failed
        )

    def delete(self, document: Document) -> None:
        # 已进入过索引的文档必须先删 RAG，失败则保留文档，避免留下无法追踪的脏切片。
        if document.status == "published" or document.index_status != "not_indexed":
            try:
                self.sync.delete(document.id)
            except RagSyncError as exc:
                document.index_status = "failed"
                document.index_error = str(exc)[:1000]
                self.db.commit()
                raise
        self.documents.delete(document)
        self.db.commit()
        self._clear_cache()

    # ---------- 索引状态 ----------
    def _sync_published(self, document: Document) -> bool:
        try:
            self.sync.upsert(document)
        except RagSyncError as exc:
            document.index_status = "failed"
            document.index_error = str(exc)[:1000]
            self.db.commit()
            return False
        document.index_status = "indexed"
        document.indexed_at = utcnow()
        document.index_error = None
        self.db.commit()
        return True

    def _remove_index(self, document: Document) -> bool:
        try:
            self.sync.delete(document.id)
        except RagSyncError as exc:
            document.index_status = "failed"
            document.index_error = str(exc)[:1000]
            self.db.commit()
            return False
        document.index_status = "not_indexed"
        document.indexed_at = None
        document.index_error = None
        self.db.commit()
        return True

    def _clear_cache(self) -> None:
        cache.delete_prefix("documents:")
