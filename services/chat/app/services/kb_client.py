"""知识库模式客户端：转发项目一（rag-agent-kb）的 /chat SSE 接口。"""
from __future__ import annotations

import json
from typing import AsyncIterator

import httpx

from app.config import settings


class KBError(RuntimeError):
    pass


class KBClient:
    """把项目一的 SSE 事件翻译成 (kind, payload)：token / sources / done。"""

    def __init__(self, base_url: str | None = None):
        self.base_url = (base_url or settings.kb_base_url).rstrip("/")

    async def stream_answer(self, question: str, session_id: str,
                            rerank: bool | None = None, *,
                            user_id: int, permissions: list[str],
                            is_superuser: bool = False) -> AsyncIterator[tuple[str, dict]]:
        payload = {
            "question": question,
            "session_id": session_id,
            "mode": "rag",
            "rerank": settings.kb_rerank if rerank is None else rerank,
            "use_agent": False,
        }
        headers = {
            "X-Service-Token": settings.rag_service_token,
            "X-User-Id": str(user_id),
            "X-User-Permissions": ",".join(permissions),
            "X-User-Superuser": "1" if is_superuser else "0",
        }
        timeout = httpx.Timeout(settings.kb_timeout, connect=5.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream("POST", f"{self.base_url}/chat", json=payload,
                                     headers=headers) as resp:
                if resp.status_code >= 400:
                    body = (await resp.aread()).decode("utf-8", "ignore")[:300]
                    raise KBError(f"知识库服务 {resp.status_code}: {body}")
                event = ""
                async for line in resp.aiter_lines():
                    line = line.strip()
                    if not line:
                        continue
                    if line.startswith("event:"):
                        event = line[len("event:"):].strip()
                        continue
                    if not line.startswith("data:"):
                        continue
                    try:
                        data = json.loads(line[len("data:"):].strip())
                    except json.JSONDecodeError:
                        continue
                    if event == "token":
                        yield "token", {"t": data.get("t", "")}
                    elif event == "sources":
                        yield "sources", {"sources": data.get("sources", [])}
                    elif event == "done":
                        yield "done", data
                        return
                    elif event == "error":
                        raise KBError(str(data))

    async def ping(self, timeout: float = 6.0) -> bool:
        # 项目一 /health 会顺带 count 向量库，实测约 2 s，超时给太紧会误报不可用
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                r = await client.get(
                    f"{self.base_url}/health",
                    headers={"X-Service-Token": settings.rag_service_token},
                )
                return r.status_code == 200
        except Exception:
            return False
