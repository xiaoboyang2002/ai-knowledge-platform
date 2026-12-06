from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import require_permission
from app.models import User
from app.schemas import RoleCreate, RoleOut, RoleUpdate
from app.services.role_service import RoleService

router = APIRouter(prefix="/api/roles", tags=["roles"])


@router.get("", response_model=list[RoleOut], summary="角色列表")
def list_roles(
    _: User = Depends(require_permission("role:read")),
    db: Session = Depends(get_db),
):
    return RoleService(db).list()


@router.post("", response_model=RoleOut, status_code=201, summary="新建角色并分配权限")
def create_role(
    payload: RoleCreate,
    _: User = Depends(require_permission("role:write")),
    db: Session = Depends(get_db),
):
    return RoleService(db).create(payload)


@router.get("/{role_id}", response_model=RoleOut, summary="角色详情")
def get_role(
    role_id: int,
    _: User = Depends(require_permission("role:read")),
    db: Session = Depends(get_db),
):
    return RoleService(db).get_or_404(role_id)


@router.patch("/{role_id}", response_model=RoleOut, summary="更新角色权限")
def update_role(
    role_id: int,
    payload: RoleUpdate,
    _: User = Depends(require_permission("role:write")),
    db: Session = Depends(get_db),
):
    service = RoleService(db)
    role = service.get_or_404(role_id)
    return service.update(role, payload)


@router.delete("/{role_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除角色")
def delete_role(
    role_id: int,
    _: User = Depends(require_permission("role:write")),
    db: Session = Depends(get_db),
):
    service = RoleService(db)
    role = service.get_or_404(role_id)
    service.delete(role)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
