from __future__ import annotations


def test_health(client, seeded):
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "ok"
    assert data["version"] == "1.0.0"


def test_meta_and_root(client, seeded):
    meta = client.get("/api/meta")
    assert meta.status_code == 200
    assert meta.json()["docs"] == "/docs"

    root = client.get("/")
    assert root.status_code == 200
    assert root.json()["health"] == "/api/health"


def test_permissions_list_and_create(client, seeded, admin_headers):
    listed = client.get("/api/permissions", headers=admin_headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 7

    created = client.post(
        "/api/permissions",
        headers=admin_headers,
        json={"code": "audit:read", "name": "查看审计日志"},
    )
    assert created.status_code == 201
    assert created.json()["code"] == "audit:read"

    duplicate = client.post(
        "/api/permissions",
        headers=admin_headers,
        json={"code": "audit:read", "name": "重复"},
    )
    assert duplicate.status_code == 409
