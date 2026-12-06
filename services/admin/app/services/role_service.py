from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import BadRequest, Conflict, NotFound
from app.models import Role, user_roles
from app.repositories.permission_repo import PermissionRepository
from app.repositories.role_repo import RoleRepository
from app.schemas import RoleCreate, RoleUpdate


class RoleService:
    def __init__(self, db: Session):
        self.db = db
        self.roles = RoleRepository(db)
        self.permissions = PermissionRepository(db)

    def get_or_404(self, role_id: int) -> Role:
        role = self.roles.get(role_id)
        if role is None:
            raise NotFound("角色不存在")
        return role

    def list(self) -> list[Role]:
        return self.roles.list()

    def _resolve_permissions(self, codes: list[str]):
        permissions = self.permissions.get_by_codes(codes)
        missing = set(codes) - {permission.code for permission in permissions}
        if missing:
            raise BadRequest(f"权限不存在：{', '.join(sorted(missing))}")
        return permissions

    def create(self, payload: RoleCreate) -> Role:
        if self.roles.get_by_name(payload.name):
            raise Conflict("角色名已存在")
        role = Role(
            name=payload.name,
            description=payload.description,
            permissions=self._resolve_permissions(payload.permission_codes),
        )
        self.roles.add(role)
        self.db.commit()
        self.db.refresh(role)
        return role

    def update(self, role: Role, payload: RoleUpdate) -> Role:
        if role.name == "admin" and payload.permission_codes is not None:
            raise BadRequest("admin 角色的权限不可修改")
        if payload.description is not None:
            role.description = payload.description
        if payload.permission_codes is not None:
            role.permissions = self._resolve_permissions(payload.permission_codes)
        self.db.commit()
        self.db.refresh(role)
        return role

    def delete(self, role: Role) -> None:
        if role.name == "admin":
            raise BadRequest("admin 角色不可删除")
        count = self.db.scalar(
            select(func.count()).select_from(user_roles).where(user_roles.c.role_id == role.id)
        )
        if count:
            raise Conflict("角色仍有关联用户，不能删除")
        self.roles.delete(role)
        self.db.commit()
