from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import Document


class DocumentRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, document_id: int) -> Document | None:
        return self.db.get(Document, document_id)

    def list(
        self,
        page: int,
        page_size: int,
        search: str | None = None,
        category: str | None = None,
        status: str | None = None,
        published_only: bool = False,
    ) -> tuple[list[Document], int]:
        stmt = select(Document)
        if search:
            like = f"%{search}%"
            stmt = stmt.where(or_(Document.title.ilike(like), Document.content.ilike(like)))
        if category:
            stmt = stmt.where(Document.category == category)
        if published_only:
            stmt = stmt.where(Document.status == "published")
        elif status:
            stmt = stmt.where(Document.status == status)

        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        items = self.db.scalars(
            stmt.order_by(Document.id.desc()).offset((page - 1) * page_size).limit(page_size)
        ).all()
        return list(items), total

    def add(self, document: Document) -> Document:
        self.db.add(document)
        self.db.flush()
        return document

    def list_all(self) -> list[Document]:
        return list(self.db.scalars(select(Document).order_by(Document.id)).all())

    def delete(self, document: Document) -> None:
        self.db.delete(document)
