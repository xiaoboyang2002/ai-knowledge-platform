from __future__ import annotations

from sqlalchemy.orm import Session

from app.errors import Conflict
from app.models import Permission
from app.repositories.permission_repo import PermissionRepository
from app.schemas import PermissionCreate


class PermissionService:
    def __init__(self, db: Session):
        self.db = db
        self.permissions = PermissionRepository(db)

    def list(self) -> list[Permission]:
        return self.permissions.list()

    def create(self, payload: PermissionCreate) -> Permission:
        if self.permissions.get_by_code(payload.code):
            raise Conflict("权限编码已存在")
        permission = Permission(
            code=payload.code,
            name=payload.name,
            description=payload.description,
        )
        self.permissions.add(permission)
        self.db.commit()
        self.db.refresh(permission)
        return permission
