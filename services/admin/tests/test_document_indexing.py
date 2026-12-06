from __future__ import annotations


def _create(client, headers, **overrides):
    payload = {
        "title": "索引测试文档",
        "content": "第一版内容：FastAPI 知识库。",
        "category": "guide",
        "status": "draft",
        **overrides,
    }
    return client.post("/api/documents", headers=headers, json=payload)


def test_draft_is_not_indexed(client, seeded, editor_headers, rag_sync):
    response = _create(client, editor_headers)
    assert response.status_code == 201
    document = response.json()
    assert document["version"] == 1
    assert document["index_status"] == "not_indexed"
    assert rag_sync.calls == []


def test_publish_and_update_increment_version(client, seeded, editor_headers, rag_sync):
    created = _create(client, editor_headers)
    document_id = created.json()["id"]

    published = client.post(f"/api/documents/{document_id}/publish", headers=editor_headers)
    assert published.status_code == 200
    assert published.json()["status"] == "published"
    assert published.json()["index_status"] == "indexed"
    assert rag_sync.calls[-1][:3] == ("upsert", document_id, 1)

    updated = client.patch(
        f"/api/documents/{document_id}",
        headers=editor_headers,
        json={"content": "第二版内容：命中新版本。"},
    )
    assert updated.status_code == 200
    assert updated.json()["version"] == 2
    assert updated.json()["index_status"] == "indexed"
    assert rag_sync.calls[-1][:3] == ("upsert", document_id, 2)


def test_unpublish_removes_index(client, seeded, editor_headers, rag_sync):
    created = _create(client, editor_headers, status="published")
    document_id = created.json()["id"]
    assert created.json()["index_status"] == "indexed"

    unpublished = client.post(f"/api/documents/{document_id}/unpublish", headers=editor_headers)
    assert unpublished.status_code == 200
    assert unpublished.json()["status"] == "draft"
    assert unpublished.json()["index_status"] == "not_indexed"
    assert ("delete", document_id) in rag_sync.calls


def test_delete_published_removes_index(client, seeded, editor_headers, rag_sync):
    created = _create(client, editor_headers, status="published")
    document_id = created.json()["id"]

    deleted = client.delete(f"/api/documents/{document_id}", headers=editor_headers)
    assert deleted.status_code == 204
    assert ("delete", document_id) in rag_sync.calls


def test_rag_failure_marks_failed_and_reindex_retries(client, seeded, editor_headers, rag_sync):
    rag_sync.fail = True
    created = _create(client, editor_headers, status="published")
    assert created.status_code == 201
    document_id = created.json()["id"]
    assert created.json()["index_status"] == "failed"
    assert created.json()["index_error"]

    rag_sync.fail = False
    retried = client.post(f"/api/documents/{document_id}/reindex", headers=editor_headers)
    assert retried.status_code == 200
    assert retried.json()["index_status"] == "indexed"
    assert retried.json()["index_error"] is None


def test_reindex_all(client, seeded, editor_headers, rag_sync):
    _create(client, editor_headers, status="published", title="发布一")
    _create(client, editor_headers, status="published", title="发布二")
    _create(client, editor_headers, status="draft", title="草稿")

    response = client.post("/api/documents/reindex", headers=editor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert body["indexed"] == 2
    assert body["failed"] == 0
