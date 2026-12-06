from __future__ import annotations


def test_admin_lists_users(client, seeded, admin_headers):
    response = client.get("/api/users", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert {item["username"] for item in data["items"]} == {"admin", "editor", "viewer"}


def test_admin_creates_user_and_assigns_role(client, seeded, admin_headers):
    response = client.post(
        "/api/users",
        headers=admin_headers,
        json={
            "username": "alice",
            "email": "alice@example.com",
            "password": "alice1234",
            "full_name": "Alice",
            "role_names": ["viewer"],
        },
    )
    assert response.status_code == 201, response.text
    user = response.json()
    assert user["username"] == "alice"
    assert user["roles"][0]["name"] == "viewer"

    detail = client.get(f"/api/users/{user['id']}", headers=admin_headers)
    assert detail.status_code == 200
    assert detail.json()["email"] == "alice@example.com"


def test_duplicate_username_conflict(client, seeded, admin_headers):
    response = client.post(
        "/api/users",
        headers=admin_headers,
        json={
            "username": "editor",
            "email": "another@example.com",
            "password": "password123",
        },
    )
    assert response.status_code == 409


def test_unknown_role_rejected(client, seeded, admin_headers):
    response = client.post(
        "/api/users",
        headers=admin_headers,
        json={
            "username": "bob",
            "email": "bob@example.com",
            "password": "password123",
            "role_names": ["ghost"],
        },
    )
    assert response.status_code == 400


def test_viewer_cannot_list_or_create_users(client, seeded, viewer_headers):
    assert client.get("/api/users", headers=viewer_headers).status_code == 403
    response = client.post(
        "/api/users",
        headers=viewer_headers,
        json={
            "username": "mallory",
            "email": "mallory@example.com",
            "password": "password123",
        },
    )
    assert response.status_code == 403


def test_update_and_deactivate_user(client, seeded, admin_headers):
    user_id = seeded["viewer"].id
    response = client.patch(
        f"/api/users/{user_id}",
        headers=admin_headers,
        json={"full_name": "只读用户", "is_active": False},
    )
    assert response.status_code == 200
    assert response.json()["full_name"] == "只读用户"
    assert response.json()["is_active"] is False

    login_response = client.post(
        "/api/auth/login",
        data={"username": "viewer", "password": "viewer123"},
    )
    assert login_response.status_code == 401


def test_delete_user_and_self_delete_guard(client, seeded, admin_headers):
    user_id = seeded["viewer"].id
    response = client.delete(f"/api/users/{user_id}", headers=admin_headers)
    assert response.status_code == 204
    assert client.get(f"/api/users/{user_id}", headers=admin_headers).status_code == 404

    self_delete = client.delete(f"/api/users/{seeded['admin'].id}", headers=admin_headers)
    assert self_delete.status_code == 400
