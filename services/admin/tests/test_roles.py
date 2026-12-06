from __future__ import annotations


def test_list_roles(client, seeded, admin_headers):
    response = client.get("/api/roles", headers=admin_headers)
    assert response.status_code == 200
    assert {item["name"] for item in response.json()} == {"admin", "editor", "viewer"}


def test_create_update_and_delete_role(client, seeded, admin_headers):
    created = client.post(
        "/api/roles",
        headers=admin_headers,
        json={
            "name": "auditor",
            "description": "审计只读",
            "permission_codes": ["document:read"],
        },
    )
    assert created.status_code == 201, created.text
    role = created.json()
    assert role["name"] == "auditor"
    assert [p["code"] for p in role["permissions"]] == ["document:read"]

    updated = client.patch(
        f"/api/roles/{role['id']}",
        headers=admin_headers,
        json={"description": "审计", "permission_codes": ["document:read", "document:write"]},
    )
    assert updated.status_code == 200
    assert {p["code"] for p in updated.json()["permissions"]} == {"document:read", "document:write"}

    deleted = client.delete(f"/api/roles/{role['id']}", headers=admin_headers)
    assert deleted.status_code == 204


def test_duplicate_role_conflict(client, seeded, admin_headers):
    response = client.post(
        "/api/roles",
        headers=admin_headers,
        json={"name": "viewer", "permission_codes": []},
    )
    assert response.status_code == 409


def test_unknown_permission_rejected(client, seeded, admin_headers):
    response = client.post(
        "/api/roles",
        headers=admin_headers,
        json={"name": "ghost", "permission_codes": ["ghost:read"]},
    )
    assert response.status_code == 400


def test_viewer_cannot_manage_roles(client, seeded, viewer_headers):
    assert client.get("/api/roles", headers=viewer_headers).status_code == 403
    assert client.post(
        "/api/roles",
        headers=viewer_headers,
        json={"name": "hacker", "permission_codes": []},
    ).status_code == 403


def test_admin_role_protected_and_role_in_use(client, seeded, admin_headers):
    admin_role = next(role for role in seeded["roles"] if role.name == "admin")
    response = client.patch(
        f"/api/roles/{admin_role.id}",
        headers=admin_headers,
        json={"permission_codes": []},
    )
    assert response.status_code == 400

    viewer_role = next(role for role in seeded["roles"] if role.name == "viewer")
    response = client.delete(f"/api/roles/{viewer_role.id}", headers=admin_headers)
    assert response.status_code == 409
