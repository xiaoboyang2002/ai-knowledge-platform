from __future__ import annotations

from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class PermissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    description: str | None = None


class PermissionCreate(BaseModel):
    code: str = Field(min_length=3, max_length=80, pattern=r"^[a-z0-9_]+:[a-z0-9_]+$")
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=255)


class RoleBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None = None
    permissions: list[PermissionOut] = []
    created_at: datetime


class RoleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=50, pattern=r"^[a-z0-9_-]+$")
    description: str | None = Field(default=None, max_length=255)
    permission_codes: list[str] = []


class RoleUpdate(BaseModel):
    description: str | None = Field(default=None, max_length=255)
    permission_codes: list[str] | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr
    full_name: str | None = None
    is_active: bool
    is_superuser: bool
    roles: list[RoleBrief] = []
    created_at: datetime


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=100)
    is_active: bool = True
    is_superuser: bool = False
    role_names: list[str] = []


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=100)
    is_active: bool | None = None
    is_superuser: bool | None = None
    role_names: list[str] | None = None


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    category: str
    status: Literal["draft", "published"]
    version: int
    index_status: Literal["not_indexed", "pending", "indexed", "failed"]
    indexed_at: datetime | None = None
    index_error: str | None = None
    owner_id: int | None = None
    created_at: datetime
    updated_at: datetime


class DocumentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    category: str = Field(default="general", min_length=1, max_length=50)
    status: Literal["draft", "published"] = "draft"


class DocumentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1)
    category: str | None = Field(default=None, min_length=1, max_length=50)
    status: Literal["draft", "published"] | None = None


class ReindexResult(BaseModel):
    total: int
    indexed: int
    removed: int
    failed: int


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut
    permissions: list[str] = []


class MeOut(UserOut):
    permissions: list[str] = []


class HealthOut(BaseModel):
    status: str
    database: str
    cache: str
    version: str


class MetaOut(BaseModel):
    app: str
    version: str
    docs: str
    openapi: str
