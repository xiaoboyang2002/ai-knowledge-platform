from __future__ import annotations

from sqlalchemy.orm import Session

from app.errors import BadRequest, Conflict, NotFound
from app.models import User
from app.repositories.role_repo import RoleRepository
from app.repositories.user_repo import UserRepository
from app.schemas import UserCreate, UserUpdate
from app.security import hash_password


class UserService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UserRepository(db)
        self.roles = RoleRepository(db)

    def get_or_404(self, user_id: int) -> User:
        user = self.users.get(user_id)
        if user is None:
            raise NotFound("用户不存在")
        return user

    def list(self, page: int, page_size: int, search: str | None = None) -> tuple[list[User], int]:
        return self.users.list(page, page_size, search)

    def create(self, payload: UserCreate) -> User:
        if self.users.get_by_username(payload.username):
            raise Conflict("用户名已存在")
        if self.users.get_by_email(str(payload.email)):
            raise Conflict("邮箱已被使用")

        roles = self.roles.get_by_names(payload.role_names)
        missing = set(payload.role_names) - {role.name for role in roles}
        if missing:
            raise BadRequest(f"角色不存在：{', '.join(sorted(missing))}")

        user = User(
            username=payload.username,
            email=str(payload.email),
            full_name=payload.full_name,
            hashed_password=hash_password(payload.password),
            is_active=payload.is_active,
            is_superuser=payload.is_superuser,
            roles=roles,
        )
        self.users.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def update(self, user: User, payload: UserUpdate) -> User:
        if payload.email is not None and str(payload.email) != user.email:
            existing = self.users.get_by_email(str(payload.email))
            if existing is not None and existing.id != user.id:
                raise Conflict("邮箱已被使用")
            user.email = str(payload.email)
        if payload.password is not None:
            user.hashed_password = hash_password(payload.password)
        if payload.full_name is not None:
            user.full_name = payload.full_name
        if payload.is_active is not None:
            user.is_active = payload.is_active
        if payload.is_superuser is not None:
            user.is_superuser = payload.is_superuser
        if payload.role_names is not None:
            roles = self.roles.get_by_names(payload.role_names)
            missing = set(payload.role_names) - {role.name for role in roles}
            if missing:
                raise BadRequest(f"角色不存在：{', '.join(sorted(missing))}")
            user.roles = roles

        self.db.commit()
        self.db.refresh(user)
        return user

    def delete(self, user: User) -> None:
        if user.is_superuser:
            raise BadRequest("不能删除超级管理员")
        self.users.delete(user)
        self.db.commit()
