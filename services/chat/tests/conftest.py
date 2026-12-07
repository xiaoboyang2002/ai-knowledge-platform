"""测试夹具：独立 SQLite + 假 Ollama / 假知识库，不依赖真实模型。"""
from __future__ import annotations

import os
import tempfile
from datetime import datetime, timedelta, timezone

# 必须在导入 app 之前设置，settings 在模块导入时实例化
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp(prefix='ai-chat-test-')}/test.db"
os.environ["JWT_SECRET"] = "test-secret-0123456789-0123456789-abcdef"
os.environ["JWT_ISSUER"] = "ai-knowledge-platform"
os.environ["JWT_AUDIENCE"] = "knowledge-platform"
os.environ["RAG_SERVICE_TOKEN"] = "test-rag-token"

import jwt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.routers.deps import get_chat_service  # noqa: E402
from app.services.chat_service import ChatService  # noqa: E402

JWT_SECRET = os.environ["JWT_SECRET"]


def make_token(
    user_id: int = 1,
    username: str = "admin",
    permissions: list[str] | None = None,
    is_superuser: bool = True,
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "username": username,
        "roles": ["admin"] if is_superuser else ["viewer"],
        "permissions": permissions if permissions is not None else [
            "chat:use", "user:read", "user:write", "role:read", "role:write",
            "document:read", "document:write",
        ],
        "is_superuser": is_superuser,
        "iss": "ai-knowledge-platform",
        "aud": "knowledge-platform",
        "iat": now,
        "exp": now + timedelta(hours=1),
        "type": "access",
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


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
    async def stream_answer(self, question, session_id, rerank=None, **kwargs):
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
def auth_headers():
    return {"Authorization": f"Bearer {make_token()}"}


@pytest.fixture()
def viewer_headers():
    return {"Authorization": f"Bearer {make_token(user_id=3, username='viewer',
                                                    permissions=['chat:use', 'document:read'],
                                                    is_superuser=False)}"}


@pytest.fixture()
def other_headers():
    return {"Authorization": f"Bearer {make_token(user_id=2, username='editor',
                                                    permissions=['chat:use', 'document:read',
                                                                 'document:write'],
                                                    is_superuser=False)}"}


@pytest.fixture()
def client(auth_headers):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    app.dependency_overrides[get_chat_service] = lambda: ChatService(ollama=FakeOllama(), kb=FakeKB())
    with TestClient(app) as c:
        c.headers.update(auth_headers)
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def boom_client(auth_headers):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    app.dependency_overrides[get_chat_service] = lambda: ChatService(ollama=FakeOllama(boom=True), kb=FakeKB())
    with TestClient(app) as c:
        c.headers.update(auth_headers)
        yield c
    app.dependency_overrides.clear()
