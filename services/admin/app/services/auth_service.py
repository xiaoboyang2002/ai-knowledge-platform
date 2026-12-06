from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import User
from app.repositories.user_repo import UserRepository
from app.security import verify_password


class AuthService:
    def __init__(self, db: Session):
        self.users = UserRepository(db)

    def authenticate(self, username: str, password: str) -> User | None:
        user = self.users.get_by_username(username)
        if user is None or not user.is_active:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user
