from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Permission


class PermissionRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_code(self, code: str) -> Permission | None:
        return self.db.scalar(select(Permission).where(Permission.code == code))

    def get_by_codes(self, codes: list[str]) -> list[Permission]:
        if not codes:
            return []
        return list(self.db.scalars(select(Permission).where(Permission.code.in_(codes))).all())

    def list(self) -> list[Permission]:
        return list(self.db.scalars(select(Permission).order_by(Permission.id)).all())

    def add(self, permission: Permission) -> Permission:
        self.db.add(permission)
        self.db.flush()
        return permission
