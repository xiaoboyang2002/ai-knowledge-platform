"""统一 JWT 认证：chat 只校验 admin 签发的 token，不保存密码。"""
from __future__ import annotations

from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    id: int
    username: str
    roles: tuple[str, ...]
    permissions: frozenset[str]
    is_superuser: bool = False


def _unauthorized(detail: str = "无效或过期的 token") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> CurrentUser:
    if credentials is None:
        raise _unauthorized("缺少 Bearer token")

    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
        )
        if payload.get("type") != "access":
            raise _unauthorized("token 类型错误")
        user_id = int(payload.get("sub", ""))
    except (jwt.PyJWTError, TypeError, ValueError):
        raise _unauthorized()

    return CurrentUser(
        id=user_id,
        username=str(payload.get("username", "")),
        roles=tuple(payload.get("roles") or ()),
        permissions=frozenset(payload.get("permissions") or ()),
        is_superuser=bool(payload.get("is_superuser", False)),
    )


def require_permission(code: str):
    def checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.is_superuser or code in user.permissions:
            return user
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"缺少权限：{code}",
        )

    return checker
