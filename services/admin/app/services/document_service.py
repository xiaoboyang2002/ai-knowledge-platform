from __future__ import annotations

from sqlalchemy.orm import Session

from app.cache import cache
from app.config import settings
from app.errors import NotFound
from app.models import Document, User
from app.repositories.document_repo import DocumentRepository
from app.schemas import DocumentCreate, DocumentOut, DocumentUpdate, Page


class DocumentService:
    def __init__(self, db: Session):
        self.db = db
        self.documents = DocumentRepository(db)

    def list(
        self,
        page: int,
        page_size: int,
        search: str | None = None,
        category: str | None = None,
        status: str | None = None,
    ) -> Page[DocumentOut]:
        key = f"documents:list:{page}:{page_size}:{search or ''}:{category or ''}:{status or ''}"
        cached = cache.get_json(key)
        if cached is not None:
            return Page[DocumentOut].model_validate(cached)

        items, total = self.documents.list(page, page_size, search, category, status)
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

    def get_out_or_404(self, document_id: int) -> DocumentOut:
        key = f"documents:item:{document_id}"
        cached = cache.get_json(key)
        if cached is not None:
            return DocumentOut.model_validate(cached)

        document = self.get_model_or_404(document_id)
        result = DocumentOut.model_validate(document)
        cache.set_json(key, result.model_dump(), ttl=settings.cache_ttl)
        return result

    def create(self, payload: DocumentCreate, owner: User) -> Document:
        document = Document(
            title=payload.title,
            content=payload.content,
            category=payload.category,
            status=payload.status,
            owner_id=owner.id,
        )
        self.documents.add(document)
        self.db.commit()
        self.db.refresh(document)
        cache.delete_prefix("documents:")
        return document

    def update(self, document: Document, payload: DocumentUpdate) -> Document:
        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            setattr(document, field, value)
        self.db.commit()
        self.db.refresh(document)
        cache.delete_prefix("documents:")
        return document

    def delete(self, document: Document) -> None:
        self.documents.delete(document)
        self.db.commit()
        cache.delete_prefix("documents:")
