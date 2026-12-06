"""检查最近一个知识库会话的持久化结果。"""
from __future__ import annotations

import httpx

BASE = "http://127.0.0.1:8100"
with httpx.Client(timeout=30) as c:
    convs = c.get(f"{BASE}/api/conversations").json()
    kb = next((x for x in convs if x["title"] == "KB冒烟"), None)
    if kb is None:
        print("找不到 KB冒烟 会话")
        raise SystemExit(1)
    print("use_kb:", kb["use_kb"], "| messages:", kb["message_count"])
    msgs = c.get(f"{BASE}/api/conversations/{kb['id']}/messages").json()
    print("roles:", [m["role"] for m in msgs])
    last = msgs[-1]
    print("sources:", [s.get("source") for s in (last["sources"] or [])][:5])
    print("first_token_ms:", last["first_token_ms"], "| latency_ms:", last["latency_ms"])
    print("answer head:", last["content"][:60].replace("\n", " "))
