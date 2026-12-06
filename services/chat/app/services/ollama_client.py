"""Ollama 异步流式客户端。"""
from __future__ import annotations

import json
from typing import AsyncIterator

import httpx

from app.config import settings


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, base_url: str | None = None, model: str | None = None):
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.llm_model

    async def stream_chat(self, messages: list[dict], *, model: str | None = None,
                          temperature: float | None = None,
                          max_tokens: int | None = None) -> AsyncIterator[str]:
        payload = {
            "model": model or self.model,
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": settings.llm_temperature if temperature is None else temperature,
                "num_predict": max_tokens or settings.llm_max_tokens,
            },
        }
        if not settings.llm_think:
            payload["think"] = False       # 否则 thinking 占满 num_predict，正文一个字都不出
        timeout = httpx.Timeout(settings.request_timeout, connect=10.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            while True:
                async with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as resp:
                    if resp.status_code == 400 and "think" in payload:
                        await resp.aread()             # 旧模型不认 think：去掉重试一次
                        payload.pop("think")
                        continue
                    if resp.status_code >= 400:
                        body = (await resp.aread()).decode("utf-8", "ignore")[:300]
                        raise OllamaError(f"Ollama {resp.status_code}: {body}")
                    async for line in resp.aiter_lines():
                        if not line.strip():
                            continue
                        try:
                            obj = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        if obj.get("error"):
                            raise OllamaError(str(obj["error"]))
                        piece = (obj.get("message") or {}).get("content") or ""
                        if piece:
                            yield piece
                        if obj.get("done"):
                            return

    async def list_models(self, timeout: float = 3.0) -> list[str]:
        async with httpx.AsyncClient(timeout=timeout) as client:
            r = await client.get(f"{self.base_url}/api/tags")
            r.raise_for_status()
            return [m.get("name", "") for m in r.json().get("models", [])]

    async def ping(self, timeout: float = 2.0) -> bool:
        try:
            await self.list_models(timeout=timeout)
            return True
        except Exception:
            return False
