"""会话 CRUD 接口测试。"""
from __future__ import annotations


def test_conversation_crud(client):
    created = client.post("/api/conversations", json={"title": "测试会话"})
    assert created.status_code == 200
    conv = created.json()
    cid = conv["id"]
    assert conv["title"] == "测试会话" and conv["message_count"] == 0

    listed = client.get("/api/conversations").json()
    assert any(c["id"] == cid for c in listed)

    renamed = client.patch(f"/api/conversations/{cid}", json={"title": "改名了"})
    assert renamed.status_code == 200 and renamed.json()["title"] == "改名了"

    detail = client.get(f"/api/conversations/{cid}")
    assert detail.status_code == 200 and detail.json()["title"] == "改名了"

    assert client.get(f"/api/conversations/{cid}/messages").json() == []

    deleted = client.delete(f"/api/conversations/{cid}")
    assert deleted.status_code == 204
    assert client.get(f"/api/conversations/{cid}").status_code == 404


def test_missing_conversation_returns_404(client):
    assert client.get("/api/conversations/not-exist").status_code == 404
    assert client.patch("/api/conversations/not-exist", json={"title": "x"}).status_code == 404
    assert client.delete("/api/conversations/not-exist").status_code == 404
