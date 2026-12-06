from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Role


class RoleRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, role_id: int) -> Role | None:
        return self.db.get(Role, role_id)

    def get_by_name(self, name: str) -> Role | None:
        return self.db.scalar(select(Role).where(Role.name == name))

    def get_by_names(self, names: list[str]) -> list[Role]:
        if not names:
            return []
        return list(self.db.scalars(select(Role).where(Role.name.in_(names))).all())

    def list(self) -> list[Role]:
        return list(self.db.scalars(select(Role).order_by(Role.id)).all())

    def add(self, role: Role) -> Role:
        self.db.add(role)
        self.db.flush()
        return role

    def delete(self, role: Role) -> None:
        self.db.delete(role)
