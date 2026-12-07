"""统一 JWT 与会话隔离测试。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt

from app.config import settings
from tests.conftest import make_token, parse_sse


def test_anonymous_chat_is_401(client):
    response = client.get("/api/conversations", headers={"Authorization": ""})
    assert response.status_code == 401


def test_invalid_token_is_401(client):
    response = client.get("/api/conversations", headers={"Authorization": "Bearer not-a-token"})
    assert response.status_code == 401


def test_expired_and_tampered_jwt_are_401(client):
    now = datetime.now(timezone.utc)
    expired = jwt.encode(
        {
            "sub": "1",
            "username": "admin",
            "roles": ["admin"],
            "permissions": ["chat:use"],
            "is_superuser": False,
            "iss": settings.jwt_issuer,
            "aud": settings.jwt_audience,
            "iat": now - timedelta(hours=2),
            "exp": now - timedelta(hours=1),
            "type": "access",
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    assert client.get(
        "/api/conversations", headers={"Authorization": f"Bearer {expired}"}
    ).status_code == 401

    valid = make_token()
    tampered = valid[:-1] + ("A" if valid[-1] != "A" else "B")
    assert client.get(
        "/api/conversations", headers={"Authorization": f"Bearer {tampered}"}
    ).status_code == 401


def test_missing_chat_permission_is_403(client):
    token = make_token(user_id=9, username="no-chat", permissions=["document:read"], is_superuser=False)
    response = client.get("/api/conversations", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


def test_conversation_is_isolated_by_owner(client, other_headers):
    created = client.post("/api/conversations", json={"title": "admin 的会话"}).json()
    cid = created["id"]

    assert client.get("/api/conversations", headers=other_headers).json() == []
    assert client.get(f"/api/conversations/{cid}", headers=other_headers).status_code == 404
    assert client.patch(f"/api/conversations/{cid}", headers=other_headers,
                        json={"title": "偷改"}).status_code == 404
    assert client.delete(f"/api/conversations/{cid}", headers=other_headers).status_code == 404


def test_kb_mode_requires_document_read(client):
    token = make_token(user_id=8, username="chat-only", permissions=["chat:use"], is_superuser=False)
    headers = {"Authorization": f"Bearer {token}"}
    with client.stream("POST", "/api/chat", headers=headers,
                       json={"content": "知识库问题", "use_kb": True}) as response:
        assert response.status_code == 200
        events = parse_sse("".join(response.iter_text()))
    assert events[0][0] == "error"
    assert "document:read" in events[0][1]["message"]
