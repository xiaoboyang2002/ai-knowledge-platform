"""SSE 问答链路测试：事件顺序、落库、标题、重答、失败处理。"""
from __future__ import annotations

from tests.conftest import parse_sse


def _chat(client, payload: dict) -> list[tuple[str, dict]]:
    with client.stream("POST", "/api/chat", json=payload) as resp:
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        return parse_sse("".join(resp.iter_text()))


def test_chat_streams_and_persists(client):
    events = _chat(client, {"content": "你好，介绍一下你自己"})
    names = [e for e, _ in events]
    assert names[0] == "meta" and names[-1] == "done"
    assert "token" in names

    meta = events[0][1]
    assert meta["mode"] == "chat" and meta["title"].startswith("你好")
    cid = meta["conversation_id"]

    tokens = "".join(p["t"] for e, p in events if e == "token")
    assert tokens == "你好，我是假模型"

    messages = client.get(f"/api/conversations/{cid}/messages").json()
    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert messages[1]["content"] == "你好，我是假模型"
    assert messages[1]["latency_ms"] is not None

    conv = client.get(f"/api/conversations/{cid}").json()
    assert conv["message_count"] == 2


def test_regenerate_replaces_answer_without_new_user_message(client):
    first = _chat(client, {"content": "第一个问题"})
    cid = first[0][1]["conversation_id"]

    second = _chat(client, {"conversation_id": cid, "regenerate": True})
    assert [e for e, _ in second][-1] == "done"

    messages = client.get(f"/api/conversations/{cid}/messages").json()
    assert [m["role"] for m in messages] == ["user", "assistant"]     # 没有多出一条
    assert messages[0]["content"] == "第一个问题"


def test_first_message_renames_default_conversation(client):
    """手动新建的会话标题也是“新会话”，首条消息后要自动补标题（回归）。"""
    conv = client.post("/api/conversations", json={"title": "新会话"}).json()
    events = _chat(client, {"conversation_id": conv["id"], "content": "如何用 Docker 部署 FastAPI？"})
    assert events[0][1]["title"].startswith("如何用 Docker")
    assert client.get(f"/api/conversations/{conv['id']}").json()["title"].startswith("如何用 Docker")


def test_edit_truncates_and_resends(client):
    first = _chat(client, {"content": "第一问"})
    cid = first[0][1]["conversation_id"]
    _chat(client, {"conversation_id": cid, "content": "第二问"})
    before = client.get(f"/api/conversations/{cid}/messages").json()
    assert len(before) == 4
    target = before[2]["id"]                       # 第二条用户消息

    edited = _chat(client, {"conversation_id": cid, "edit_message_id": target, "content": "改后的第二问"})
    assert [e for e, _ in edited][-1] == "done"

    after = client.get(f"/api/conversations/{cid}/messages").json()
    assert len(after) == 4                          # 旧问答被替换，不是追加
    assert after[0]["content"] == "第一问" and after[2]["content"] == "改后的第二问"
    assert after[2]["id"] != target and after[3]["content"] == "你好，我是假模型"


def test_edit_rejects_assistant_message(client):
    events = _chat(client, {"content": "第一问"})
    cid = events[0][1]["conversation_id"]
    msgs = client.get(f"/api/conversations/{cid}/messages").json()
    assistant_id = msgs[1]["id"]

    bad = _chat(client, {"conversation_id": cid, "edit_message_id": assistant_id, "content": "改"})
    assert bad[0][0] == "error" and "不是用户消息" in bad[0][1]["message"]


def test_kb_mode_forwards_sources(client):
    events = _chat(client, {"content": "FastAPI 怎么声明查询参数？", "use_kb": True})
    names = [e for e, _ in events]
    assert names[0] == "meta" and events[0][1]["mode"] == "kb"
    assert "sources" in names

    sources = next(p for e, p in events if e == "sources")["sources"]
    assert sources[0]["source"] == "tutorial/body.md"

    cid = events[0][1]["conversation_id"]
    messages = client.get(f"/api/conversations/{cid}/messages").json()
    assert messages[1]["sources"][0]["source"] == "tutorial/body.md"
    assert messages[1]["content"] == "根据知识库，答案是 42。"


def test_empty_content_yields_error_event(client):
    events = _chat(client, {"content": "   "})
    assert events[0][0] == "error"
    assert "不能为空" in events[0][1]["message"]


def test_generation_failure_is_reported_and_not_persisted(boom_client):
    events = _chat(boom_client, {"content": "会失败的问题"})
    names = [e for e, _ in events]
    assert "error" in names
    cid = events[0][1]["conversation_id"]

    messages = boom_client.get(f"/api/conversations/{cid}/messages").json()
    assert [m["role"] for m in messages] == ["user"]      # 空气泡被删掉
