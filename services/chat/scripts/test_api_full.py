"""接口级全量自测：对真实运行中的后端逐项验证，失败会以非 0 退出。

覆盖：健康/元信息、会话 CRUD、404、流式问答、自动标题、重新生成、
空输入、知识库模式（来源落库）、停止生成、编辑重发、max_tokens、删除级联、长输入、并发会话。
用法：python scripts/test_api_full.py
"""
from __future__ import annotations

import json
import threading
import time

import httpx

BASE = "http://127.0.0.1:8100"
PASS, FAIL = [], []


def check(name: str, cond: bool, detail: str = "") -> None:
    (PASS if cond else FAIL).append(name)
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""), flush=True)


def read_sse(resp) -> list[tuple[str, dict]]:
    events, event = [], ""
    for line in resp.iter_lines():
        if line.startswith("event:"):
            event = line[len("event:"):].strip()
        elif line.startswith("data:"):
            try:
                events.append((event, json.loads(line[len("data:"):].strip())))
            except json.JSONDecodeError:
                pass
    return events


def chat(c, payload: dict) -> list[tuple[str, dict]]:
    with c.stream("POST", f"{BASE}/api/chat", json=payload) as resp:
        assert resp.status_code == 200, resp.status_code
        return read_sse(resp)


def main() -> None:
    with httpx.Client(timeout=300) as c:
        # ---------- 健康 / 元信息 ----------
        h = c.get(f"{BASE}/api/health").json()
        check("health 返回 ok 且 Ollama 可用", h.get("status") == "ok" and h.get("ollama") is True, str(h))

        meta = c.get(f"{BASE}/api/meta").json()
        check("meta 返回模型与模型列表", meta.get("model") and isinstance(meta.get("models"), list),
              f"{meta.get('model')} / {len(meta.get('models', []))} 个")

        # ---------- CRUD ----------
        conv = c.post(f"{BASE}/api/conversations", json={"title": "接口测试"}).json()
        cid = conv["id"]
        check("新建会话", conv["title"] == "接口测试" and conv["message_count"] == 0)

        listed = c.get(f"{BASE}/api/conversations").json()
        check("会话列表包含新会话", any(x["id"] == cid for x in listed))

        renamed = c.patch(f"{BASE}/api/conversations/{cid}", json={"title": "改名后"}).json()
        check("重命名会话", renamed["title"] == "改名后")

        check("不存在的会话返回 404",
              c.get(f"{BASE}/api/conversations/nope").status_code == 404
              and c.patch(f"{BASE}/api/conversations/nope", json={"title": "x"}).status_code == 404
              and c.delete(f"{BASE}/api/conversations/nope").status_code == 404)

        # ---------- 自动标题（新建后标题应为“新会话”，首条消息后自动生成）----------
        auto = c.post(f"{BASE}/api/conversations", json={"title": "新会话"}).json()
        aid = auto["id"]
        question = "这是一个自动标题测试问题"
        events = chat(c, {"conversation_id": aid, "content": question})
        names = [e for e, _ in events]
        check("流式事件顺序 meta → token → done",
              names[0] == "meta" and "token" in names and names[-1] == "done", ",".join(names[:3]))
        answer = "".join(p["t"] for e, p in events if e == "token")
        check("流式返回了正文", len(answer) > 0, f"{len(answer)} 字")

        after = c.get(f"{BASE}/api/conversations/{aid}").json()
        check("首条消息后自动生成标题", after["title"] != "新会话" and question.startswith(after["title"][:4]),
              after["title"])

        msgs = c.get(f"{BASE}/api/conversations/{aid}/messages").json()
        check("用户消息与助手消息都已落库",
              [m["role"] for m in msgs] == ["user", "assistant"] and len(msgs[1]["content"]) > 0,
              f"{[m['role'] for m in msgs]}")

        # ---------- 重新生成 ----------
        old_answer = msgs[1]["content"]
        regen_events = chat(c, {"conversation_id": aid, "regenerate": True})
        check("重新生成事件完整", regen_events[0][0] == "meta" and regen_events[-1][0] == "done")
        msgs2 = c.get(f"{BASE}/api/conversations/{aid}/messages").json()
        check("重新生成不新增用户消息", [m["role"] for m in msgs2] == ["user", "assistant"], f"{[m['role'] for m in msgs2]}")
        check("重新生成替换了旧回答", msgs2[1]["id"] != msgs[1]["id"] and msgs2[1]["content"] != "",
              f"old={len(old_answer)} new={len(msgs2[1]['content'])}")

        # ---------- 空输入 ----------
        empty = chat(c, {"conversation_id": aid, "content": "   "})
        check("空输入返回 error 事件", empty[0][0] == "error" and "不能为空" in empty[0][1]["message"])

        # ---------- 知识库模式 ----------
        kb_conv = c.post(f"{BASE}/api/conversations", json={"title": "KB 接口测试", "use_kb": True}).json()
        kb_events = chat(c, {"conversation_id": kb_conv["id"],
                             "content": "FastAPI 怎么声明必填的查询参数？", "use_kb": True})
        kb_names = [e for e, _ in kb_events]
        sources = next((p["sources"] for e, p in kb_events if e == "sources"), [])
        check("知识库模式返回 sources", "sources" in kb_names and len(sources) > 0, f"{len(sources)} 条")
        kb_msgs = c.get(f"{BASE}/api/conversations/{kb_conv['id']}/messages").json()
        check("知识库来源已落库", bool(kb_msgs[-1]["sources"]) and kb_msgs[-1]["sources"][0].get("source"))
        check("知识库标记写入会话", c.get(f"{BASE}/api/conversations/{kb_conv['id']}").json()["use_kb"] is True)

        # ---------- 停止生成 ----------
        stop_conv = c.post(f"{BASE}/api/conversations", json={"title": "停止测试"}).json()
        got = 0
        with c.stream("POST", f"{BASE}/api/chat",
                      json={"conversation_id": stop_conv["id"], "content": "写一篇 500 字介绍 FastAPI。"}) as resp:
            event = ""
            for line in resp.iter_lines():
                if line.startswith("event:"):
                    event = line[len("event:"):].strip()
                elif line.startswith("data:") and event == "token":
                    got += 1
                    if got >= 6:
                        break
        time.sleep(2)
        stop_msgs = c.get(f"{BASE}/api/conversations/{stop_conv['id']}/messages").json()
        stopped = [m for m in stop_msgs if m["role"] == "assistant"]
        check("停止后保存部分内容并标记 stopped",
              bool(stopped) and stopped[-1]["stopped"] is True and len(stopped[-1]["content"]) > 0,
              f"{got} tokens / {len(stopped[-1]['content']) if stopped else 0} 字")

        # ---------- 长输入 ----------
        long_conv = c.post(f"{BASE}/api/conversations", json={"title": "长输入"}).json()
        long_text = "请只回复“收到”。" + "这是一段用于测试长输入的填充文本。" * 40
        long_events = chat(c, {"conversation_id": long_conv["id"], "content": long_text})
        check("长输入（约 700 字）可正常完成", long_events[-1][0] == "done", f"{len(long_text)} 字")

        # ---------- 编辑重发 / 参数 ----------
        edit_conv = c.post(f"{BASE}/api/conversations", json={"title": "编辑测试"}).json()
        chat(c, {"conversation_id": edit_conv["id"], "content": "原始问题：1+1 等于几？只回复数字。"})
        origin = c.get(f"{BASE}/api/conversations/{edit_conv['id']}/messages").json()
        old_user_id, old_answer_id = origin[0]["id"], origin[1]["id"]

        edit_events = chat(c, {
            "conversation_id": edit_conv["id"],
            "edit_message_id": old_user_id,
            "content": "修改后：2+2 等于几？只回复数字。",
            "max_tokens": 256,
        })
        check("编辑重发事件完整", edit_events[0][0] == "meta" and edit_events[-1][0] == "done",
              f"{len(edit_events)} 个事件")
        edited = c.get(f"{BASE}/api/conversations/{edit_conv['id']}/messages").json()
        check("编辑后只保留一轮消息", [m["role"] for m in edited] == ["user", "assistant"],
              f"{len(edited)} 条")
        check("用户消息被替换且回答重新生成",
              edited[0]["content"].startswith("修改后") and edited[1]["id"] != old_answer_id
              and "4" in edited[1]["content"], edited[1]["content"][:40])

        reject = chat(c, {"conversation_id": edit_conv["id"],
                          "edit_message_id": edited[1]["id"], "content": "改助手消息"})
        check("编辑助手消息被拒绝", reject[0][0] == "error", reject[0][1].get("message", ""))

        limited = chat(c, {"conversation_id": edit_conv["id"], "content": "写一段 300 字的介绍。",
                           "max_tokens": 128})
        check("max_tokens 参数可透传", limited[-1][0] == "done",
              f"{limited[-1][1].get('chars')} 字")

        # ---------- 删除级联 ----------
        tmp = c.post(f"{BASE}/api/conversations", json={"title": "待删除"}).json()
        chat(c, {"conversation_id": tmp["id"], "content": "只回复：好"})
        assert c.delete(f"{BASE}/api/conversations/{tmp['id']}").status_code == 204
        check("删除会话后消息接口 404", c.get(f"{BASE}/api/conversations/{tmp['id']}/messages").status_code == 404)

        # ---------- 并发两个会话 ----------
        results: dict[str, bool] = {}

        def worker(name: str) -> None:
            try:
                cv = httpx.Client(timeout=300).post(f"{BASE}/api/conversations",
                                                    json={"title": f"并发-{name}"}).json()
                ev = chat(httpx.Client(timeout=300), {"conversation_id": cv["id"],
                                                      "content": "用一句话说明什么是向量数据库。"})
                results[name] = ev[-1][0] == "done"
            except Exception as exc:  # noqa: BLE001
                results[name] = False
                print("并发异常", name, exc)

        threads = [threading.Thread(target=worker, args=(n,)) for n in ("a", "b")]
        [t.start() for t in threads]
        [t.join() for t in threads]
        check("两个会话并发生成都成功", all(results.values()), str(results))

    print(f"\n===== 结果：{len(PASS)} passed, {len(FAIL)} failed =====")
    if FAIL:
        print("失败项：", FAIL)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
