"""后端冒烟：健康检查 + 建会话 + 真实流式问答（需先启动 uvicorn 与 Ollama）。

用法：python scripts/smoke_backend.py [base_url]
"""
from __future__ import annotations

import json
import sys

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8100"


def main() -> None:
    with httpx.Client(timeout=300) as client:
        print("health:", json.dumps(client.get(f"{BASE}/api/health").json(), ensure_ascii=False))

        conv = client.post(f"{BASE}/api/conversations", json={"title": "冒烟会话"}).json()
        print("conversation:", conv["id"])

        tokens, meta, done = [], None, None
        with client.stream("POST", f"{BASE}/api/chat",
                           json={"conversation_id": conv["id"],
                                 "content": "用两句话说明什么是 RAG。"}) as resp:
            print("status:", resp.status_code, resp.headers.get("content-type"))
            event = ""
            for line in resp.iter_lines():
                if line.startswith("event:"):
                    event = line[len("event:"):].strip()
                elif line.startswith("data:"):
                    data = json.loads(line[len("data:"):])
                    if event == "meta":
                        meta = data
                    elif event == "token":
                        tokens.append(data["t"])
                    elif event == "done":
                        done = data
                    elif event == "error":
                        print("ERROR:", data)
                        return

        print("meta:", meta)
        print("answer:", "".join(tokens)[:200])
        print("done:", done)

        messages = client.get(f"{BASE}/api/conversations/{conv['id']}/messages").json()
        print("persisted:", [(m["role"], len(m["content"])) for m in messages])


if __name__ == "__main__":
    main()
