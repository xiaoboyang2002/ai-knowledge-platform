from __future__ import annotations

import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["CACHE_ENABLED"] = "false"
os.environ["JWT_SECRET"] = "test-secret-0123456789-0123456789-abcdef"
os.environ["SEED_ADMIN_PASSWORD"] = "admin123"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401
from app.cache import cache
from app.db import Base, get_db
from app.main import app
from app.models import Permission, Role, User
from app.security import hash_password
from app.services.rag_sync import RagSyncError


class FakeRagSync:
    def __init__(self):
        self.calls: list[tuple] = []
        self.fail = False

    def upsert(self, document):
        if self.fail:
            raise RagSyncError("RAG 不可用（测试）")
        self.calls.append(("upsert", document.id, document.version, document.status))

    def delete(self, document_id: int):
        if self.fail:
            raise RagSyncError("RAG 不可用（测试）")
        self.calls.append(("delete", document_id))

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)
Base.metadata.create_all(engine)


@pytest.fixture(autouse=True)
def clean_state():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    cache.clear()
    yield


@pytest.fixture(autouse=True)
def rag_sync(monkeypatch):
    fake = FakeRagSync()
    monkeypatch.setattr(
        "app.services.document_service.RagSyncClient", lambda: fake
    )
    return fake


@pytest.fixture
def db():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db):
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def seeded(db):
    permission_defs = [
        ("chat:use", "使用聊天"),
        ("user:read", "查看用户"),
        ("user:write", "管理用户"),
        ("role:read", "查看角色"),
        ("role:write", "管理角色"),
        ("document:read", "查看文档"),
        ("document:write", "管理文档"),
    ]
    permissions = {
        code: Permission(code=code, name=name)
        for code, name in permission_defs
    }
    db.add_all(list(permissions.values()))
    db.flush()

    admin_role = Role(name="admin", permissions=list(permissions.values()))
    editor_role = Role(
        name="editor",
        permissions=[permissions["chat:use"], permissions["document:read"], permissions["document:write"]],
    )
    viewer_role = Role(name="viewer", permissions=[permissions["chat:use"], permissions["document:read"]])
    db.add_all([admin_role, editor_role, viewer_role])
    db.flush()

    admin = User(
        username="admin",
        email="admin@example.com",
        full_name="管理员",
        hashed_password=hash_password("admin123"),
        is_active=True,
        is_superuser=True,
        roles=[admin_role],
    )
    editor = User(
        username="editor",
        email="editor@example.com",
        full_name="编辑",
        hashed_password=hash_password("editor123"),
        is_active=True,
        roles=[editor_role],
    )
    viewer = User(
        username="viewer",
        email="viewer@example.com",
        full_name="访客",
        hashed_password=hash_password("viewer123"),
        is_active=True,
        roles=[viewer_role],
    )
    db.add_all([admin, editor, viewer])
    db.commit()
    return {"admin": admin, "editor": editor, "viewer": viewer, "roles": [admin_role, editor_role, viewer_role]}


def login(client: TestClient, username: str, password: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        data={"username": username, "password": password},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def admin_headers(client, seeded):
    return login(client, "admin", "admin123")


@pytest.fixture
def editor_headers(client, seeded):
    return login(client, "editor", "editor123")


@pytest.fixture
def viewer_headers(client, seeded):
    return login(client, "viewer", "viewer123")
