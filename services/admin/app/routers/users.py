from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.dependencies import get_current_user, require_permission
from app.errors import BadRequest
from app.models import User
from app.schemas import Page, UserCreate, UserOut, UserUpdate
from app.services.user_service import UserService

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=Page[UserOut], summary="用户列表（分页/搜索）")
def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(settings.page_size_default, ge=1, le=settings.page_size_max),
    search: str | None = Query(default=None, max_length=100),
    _: User = Depends(require_permission("user:read")),
    db: Session = Depends(get_db),
):
    items, total = UserService(db).list(page, page_size, search)
    return Page[UserOut](
        items=[UserOut.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=UserOut, status_code=201, summary="新建用户")
def create_user(
    payload: UserCreate,
    _: User = Depends(require_permission("user:write")),
    db: Session = Depends(get_db),
):
    return UserService(db).create(payload)


@router.get("/{user_id}", response_model=UserOut, summary="用户详情")
def get_user(
    user_id: int,
    _: User = Depends(require_permission("user:read")),
    db: Session = Depends(get_db),
):
    return UserService(db).get_or_404(user_id)


@router.patch("/{user_id}", response_model=UserOut, summary="更新用户/分配角色")
def update_user(
    user_id: int,
    payload: UserUpdate,
    _: User = Depends(require_permission("user:write")),
    db: Session = Depends(get_db),
):
    service = UserService(db)
    user = service.get_or_404(user_id)
    return service.update(user, payload)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除用户")
def delete_user(
    user_id: int,
    current_user: User = Depends(require_permission("user:write")),
    db: Session = Depends(get_db),
):
    if current_user.id == user_id:
        raise BadRequest("不能删除自己")
    service = UserService(db)
    user = service.get_or_404(user_id)
    service.delete(user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
