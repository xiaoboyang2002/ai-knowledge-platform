from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import require_permission
from app.models import User
from app.schemas import PermissionCreate, PermissionOut
from app.services.permission_service import PermissionService

router = APIRouter(prefix="/api/permissions", tags=["permissions"])


@router.get("", response_model=list[PermissionOut], summary="权限列表")
def list_permissions(
    _: User = Depends(require_permission("role:read")),
    db: Session = Depends(get_db),
):
    return PermissionService(db).list()


@router.post("", response_model=PermissionOut, status_code=201, summary="新建权限")
def create_permission(
    payload: PermissionCreate,
    _: User = Depends(require_permission("role:write")),
    db: Session = Depends(get_db),
):
    return PermissionService(db).create(payload)
