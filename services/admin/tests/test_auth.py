from __future__ import annotations


def test_login_success_and_me(client, seeded, admin_headers):
    response = client.get("/api/auth/me", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "admin"
    assert data["is_superuser"] is True
    assert data["roles"][0]["name"] == "admin"
    assert "chat:use" in data["permissions"]
    assert "document:read" in data["permissions"]


def test_login_token_contains_platform_claims(client, seeded):
    response = client.post(
        "/api/auth/login",
        data={"username": "admin", "password": "admin123"},
    )
    assert response.status_code == 200
    body = response.json()
    assert "chat:use" in body["permissions"]
    assert body["user"]["username"] == "admin"


def test_login_wrong_password(client, seeded):
    response = client.post(
        "/api/auth/login",
        data={"username": "admin", "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "用户名或密码错误"


def test_login_unknown_user(client, seeded):
    response = client.post(
        "/api/auth/login",
        data={"username": "nobody", "password": "whatever"},
    )
    assert response.status_code == 401


def test_me_requires_token(client):
    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_me_rejects_invalid_token(client):
    response = client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-token"})
    assert response.status_code == 401
