from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user, permission_codes
from app.models import User
from app.schemas import MeOut, TokenOut, UserOut
from app.security import create_access_token
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut, summary="登录获取 JWT")
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = AuthService(db).authenticate(form.username, form.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )
    codes = sorted(permission_codes(user))
    token, expires_in = create_access_token(
        str(user.id),
        username=user.username,
        roles=sorted(role.name for role in user.roles),
        permissions=codes,
        is_superuser=user.is_superuser,
    )
    return TokenOut(
        access_token=token,
        expires_in=expires_in,
        user=UserOut.model_validate(user),
        permissions=codes,
    )


@router.get("/me", response_model=MeOut, summary="当前登录用户")
def me(current_user: User = Depends(get_current_user)):
    return MeOut(
        **UserOut.model_validate(current_user).model_dump(),
        permissions=sorted(permission_codes(current_user)),
    )
