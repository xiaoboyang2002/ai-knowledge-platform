"""测试夹具：独立 SQLite + 假 Ollama / 假知识库，不依赖真实模型。"""
from __future__ import annotations

import os
import tempfile

# 必须在导入 app 之前设置，settings 在模块导入时实例化
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp(prefix='ai-chat-test-')}/test.db"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.routers.deps import get_chat_service  # noqa: E402
from app.services.chat_service import ChatService  # noqa: E402


class FakeOllama:
    def __init__(self, tokens: list[str] | None = None, boom: bool = False):
        self.tokens = tokens or ["你好", "，", "我是", "假模型"]
        self.boom = boom

    async def stream_chat(self, messages, **kwargs):
        if self.boom:
            raise RuntimeError("ollama down")
        for t in self.tokens:
            yield t

    async def ping(self, timeout: float = 2.0) -> bool:
        return True


class FakeKB:
    async def stream_answer(self, question, session_id, rerank=None):
        yield "token", {"t": "根据知识库"}
        yield "sources", {"sources": [{"idx": 1, "source": "tutorial/body.md", "score": 0.9}]}
        yield "token", {"t": "，答案是 42。"}
        yield "done", {"latency_ms": 1}

    async def ping(self, timeout: float = 2.0) -> bool:
        return True


def parse_sse(text: str) -> list[tuple[str, dict]]:
    import json
    events, current = [], ""
    for line in text.splitlines():
        if line.startswith("event:"):
            current = line[len("event:"):].strip()
        elif line.startswith("data:"):
            events.append((current, json.loads(line[len("data:"):].strip())))
    return events


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    app.dependency_overrides[get_chat_service] = lambda: ChatService(ollama=FakeOllama(), kb=FakeKB())
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def boom_client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    app.dependency_overrides[get_chat_service] = lambda: ChatService(ollama=FakeOllama(boom=True), kb=FakeKB())
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
