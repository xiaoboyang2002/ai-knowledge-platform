"""验证“停止生成”：读到前几个 token 就断开，后端应把已生成内容落库并标记 stopped。"""
from __future__ import annotations

import json
import time

import httpx

BASE = "http://127.0.0.1:8100"


def main() -> None:
    with httpx.Client(timeout=120) as c:
        conv = c.post(f"{BASE}/api/conversations", json={"title": "停止测试"}).json()
        tokens: list[str] = []
        with c.stream("POST", f"{BASE}/api/chat",
                      json={"conversation_id": conv["id"],
                            "content": "写一篇 800 字的文章介绍 FastAPI 的历史。"}) as resp:
            event = ""
            for line in resp.iter_lines():
                if line.startswith("event:"):
                    event = line[6:].strip()
                elif line.startswith("data:") and event == "token":
                    tokens.append(json.loads(line[5:])["t"])
                    if len(tokens) >= 8:
                        break                      # 主动断开，模拟前端点“停止”
        print("received tokens:", len(tokens), "".join(tokens)[:40])
        time.sleep(2.0)                            # 等后端 finally 落库

        msgs = c.get(f"{BASE}/api/conversations/{conv['id']}/messages").json()
        assistant = [m for m in msgs if m["role"] == "assistant"]
        print("messages:", [(m["role"], len(m["content"])) for m in msgs])
        assert assistant, "assistant 消息没有落库"
        a = assistant[-1]
        print("stopped:", a["stopped"], "| content len:", len(a["content"]),
              "| head:", a["content"][:40].replace("\n", " "))
        assert a["stopped"] is True and a["content"], "停止后应保存部分内容并标记 stopped"


if __name__ == "__main__":
    main()
