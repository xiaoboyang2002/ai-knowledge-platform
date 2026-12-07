"""P5 安全回归：JWT 校验与端点权限矩阵。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt

from app.config import settings


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _access_token(**overrides) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "1",
        "username": "admin",
        "roles": ["admin"],
        "permissions": ["document:read", "document:write"],
        "is_superuser": False,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "type": "access",
        **overrides,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def test_anonymous_endpoints_return_401(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/documents").status_code == 401
    assert client.get("/api/users").status_code == 401


def test_tampered_jwt_is_rejected(client, seeded):
    token = _access_token()
    tampered = token[:-1] + ("A" if token[-1] != "A" else "B")
    assert client.get("/api/auth/me", headers=_bearer(tampered)).status_code == 401


def test_expired_jwt_is_rejected(client, seeded):
    token = _access_token(exp=datetime.now(timezone.utc) - timedelta(minutes=1))
    assert client.get("/api/auth/me", headers=_bearer(token)).status_code == 401


def test_wrong_issuer_jwt_is_rejected(client, seeded):
    token = _access_token(iss="another-service")
    assert client.get("/api/auth/me", headers=_bearer(token)).status_code == 401


def test_permission_matrix(client, seeded, admin_headers, editor_headers, viewer_headers):
    # viewer：能读已发布文档，不能查看草稿，不能写文档，不能管用户/角色。
    assert client.get("/api/documents", headers=viewer_headers).status_code == 200
    assert client.get("/api/documents?status=draft", headers=viewer_headers).status_code == 403
    assert client.post(
        "/api/documents",
        headers=viewer_headers,
        json={"title": "viewer 写入", "content": "不应成功", "status": "draft"},
    ).status_code == 403
    assert client.get("/api/users", headers=viewer_headers).status_code == 403
    assert client.get("/api/roles", headers=viewer_headers).status_code == 403

    # editor：可管理文档，不能管理用户和角色。
    created = client.post(
        "/api/documents",
        headers=editor_headers,
        json={"title": "editor 文档", "content": "正常内容", "status": "draft"},
    )
    assert created.status_code == 201
    assert client.post(
        f"/api/documents/{created.json()['id']}/publish", headers=editor_headers
    ).status_code == 200
    assert client.get("/api/users", headers=editor_headers).status_code == 403
    assert client.get("/api/roles", headers=editor_headers).status_code == 403

    # admin：用户、角色、文档均可管理。
    assert client.get("/api/users", headers=admin_headers).status_code == 200
    assert client.get("/api/roles", headers=admin_headers).status_code == 200
    assert client.get("/api/documents?status=draft", headers=admin_headers).status_code == 200
