from __future__ import annotations


def _create_document(client, headers, title="测试文档", **overrides):
    payload = {
        "title": title,
        "content": "这是测试内容，包含 FastAPI 和 RBAC。",
        "category": "guide",
        "status": "published",
        **overrides,
    }
    return client.post("/api/documents", headers=headers, json=payload)


def test_editor_can_create_and_read_document(client, seeded, editor_headers):
    response = _create_document(client, editor_headers)
    assert response.status_code == 201, response.text
    document = response.json()
    assert document["title"] == "测试文档"
    assert document["owner_id"] == seeded["editor"].id

    detail = client.get(f"/api/documents/{document['id']}", headers=editor_headers)
    assert detail.status_code == 200
    assert detail.json()["content"].startswith("这是测试内容")


def test_viewer_can_read_but_not_write(client, seeded, viewer_headers, editor_headers):
    created = _create_document(client, editor_headers, title="只读测试")
    assert created.status_code == 201
    document_id = created.json()["id"]

    assert client.get("/api/documents", headers=viewer_headers).status_code == 200
    assert client.get(f"/api/documents/{document_id}", headers=viewer_headers).status_code == 200
    assert _create_document(client, viewer_headers).status_code == 403


def test_document_pagination_search_and_filters(client, seeded, editor_headers):
    for index in range(1, 6):
        _create_document(
            client,
            editor_headers,
            title=f"分页文档 {index}",
            category="api" if index % 2 else "guide",
            status="published" if index % 2 else "draft",
        )

    page = client.get(
        "/api/documents?page=1&page_size=2&search=分页&category=api",
        headers=editor_headers,
    )
    assert page.status_code == 200
    data = page.json()
    assert data["total"] == 3
    assert len(data["items"]) == 2
    assert all(item["category"] == "api" for item in data["items"])

    filtered = client.get(
        "/api/documents?status=draft&page_size=100",
        headers=editor_headers,
    )
    assert filtered.status_code == 200
    assert all(item["status"] == "draft" for item in filtered.json()["items"])


def test_update_and_delete_document(client, seeded, editor_headers):
    created = _create_document(client, editor_headers, title="待更新")
    document_id = created.json()["id"]

    updated = client.patch(
        f"/api/documents/{document_id}",
        headers=editor_headers,
        json={"title": "已更新", "status": "draft"},
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "已更新"
    assert updated.json()["status"] == "draft"

    deleted = client.delete(f"/api/documents/{document_id}", headers=editor_headers)
    assert deleted.status_code == 204
    assert client.get(f"/api/documents/{document_id}", headers=editor_headers).status_code == 404


def test_document_not_found(client, seeded, editor_headers):
    assert client.get("/api/documents/99999", headers=editor_headers).status_code == 404


def test_viewer_only_reads_published_documents(client, seeded, editor_headers, viewer_headers):
    draft = _create_document(
        client, editor_headers, title="viewer 不应看到的草稿", status="draft"
    )
    published = _create_document(
        client, editor_headers, title="viewer 可以看的已发布", status="published"
    )

    # editor 先查询并写入缓存，确认缓存不能把草稿泄露给 viewer。
    editor_page = client.get("/api/documents", headers=editor_headers)
    assert editor_page.status_code == 200
    assert editor_page.json()["total"] == 2

    viewer_page = client.get("/api/documents", headers=viewer_headers)
    assert viewer_page.status_code == 200
    body = viewer_page.json()
    assert body["total"] == 1
    assert [item["id"] for item in body["items"]] == [published.json()["id"]]

    assert client.get(
        f"/api/documents/{published.json()['id']}", headers=viewer_headers
    ).status_code == 200
    assert client.get(
        f"/api/documents/{draft.json()['id']}", headers=viewer_headers
    ).status_code == 403
    assert client.get(
        "/api/documents?status=draft", headers=viewer_headers
    ).status_code == 403
