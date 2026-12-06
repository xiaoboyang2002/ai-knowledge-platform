"""对话编排：落库 → 组上下文 → 流式生成（Ollama 或 知识库）→ 回写消息。

事件协议（SSE）：
    meta    {conversation_id, message_id, model, mode, title}
    token   {t}
    sources {sources: [...]}        # 仅知识库模式
    done    {message_id, latency_ms, first_token_ms, chars, stopped}
    error   {message}
"""
from __future__ import annotations

import asyncio
import time
from typing import AsyncIterator

from app.config import settings
from app.db import SessionLocal
from app.logging_conf import get_logger
from app.models.schemas import ChatRequest
from app.repositories import conversation_repo as repo
from app.services.kb_client import KBClient
from app.services.ollama_client import OllamaClient

log = get_logger(__name__)

SYSTEM_PROMPT = (
    "你是一个乐于助人的 AI 助手。默认用简体中文回答，用户使用其他语言时跟随用户语言。"
    "回答使用 Markdown：代码块标注语言，列表与表格按需使用。"
    "不确定的内容直接说明不确定，不要编造引用、链接或 API。"
)


class ChatService:
    def __init__(self, ollama: OllamaClient | None = None, kb: KBClient | None = None):
        self.ollama = ollama or OllamaClient()
        self.kb = kb or KBClient()

    # ---------- 主流程 ----------
    async def stream(self, req: ChatRequest, user_id: int,
                     permissions: frozenset[str] = frozenset(),
                     is_superuser: bool = False) -> AsyncIterator[tuple[str, dict]]:
        started = time.perf_counter()
        try:
            prepared = self._prepare(req, user_id, permissions, is_superuser)
        except ValueError as exc:
            yield "error", {"message": str(exc)}
            return

        conv_id, title, question, model, use_kb, assistant_id, messages = prepared
        yield "meta", {"conversation_id": conv_id, "message_id": assistant_id, "model": model,
                       "mode": "kb" if use_kb else "chat", "title": title}

        parts: list[str] = []
        sources: list = []
        first_token_ms: int | None = None
        error_box: list[str] = []
        state = {"finalized": False}

        def finalize(stopped: bool) -> None:
            if state["finalized"]:
                return
            state["finalized"] = True
            content = "".join(parts)
            latency = int((time.perf_counter() - started) * 1000)
            with SessionLocal() as db:
                if not content and (stopped or error_box):
                    repo.delete_message(db, assistant_id)     # 没吐字就中断：不留空气泡
                else:
                    repo.update_message(db, assistant_id, content=content,
                                        sources=sources or None, latency_ms=latency,
                                        first_token_ms=first_token_ms,
                                        stopped=True if stopped else None)
                conv = repo.get_conversation(db, conv_id)
                if conv is not None:
                    repo.update_conversation(db, conv)

        try:
            if use_kb:
                async for kind, payload in self.kb.stream_answer(
                    question,
                    session_id=f"kb-{conv_id}",
                    user_id=user_id,
                    permissions=sorted(permissions),
                    is_superuser=is_superuser,
                ):
                    if kind == "token":
                        t = payload.get("t", "")
                        if not t:
                            continue
                        if first_token_ms is None:
                            first_token_ms = int((time.perf_counter() - started) * 1000)
                        parts.append(t)
                        yield "token", {"t": t}
                    elif kind == "sources":
                        sources = payload.get("sources", [])
                        yield "sources", {"sources": sources}
            else:
                async for tok in self.ollama.stream_chat(messages, model=model, temperature=req.temperature,
                                                          max_tokens=req.max_tokens):
                    if not tok:
                        continue
                    if first_token_ms is None:
                        first_token_ms = int((time.perf_counter() - started) * 1000)
                    parts.append(tok)
                    yield "token", {"t": tok}
            if not parts and not use_kb:
                raise RuntimeError("模型没有返回内容（检查 Ollama 模型是否支持 think 参数）")
        except asyncio.CancelledError:          # 客户端点“停止”/断开
            finalize(stopped=True)
            raise
        except Exception as exc:                # noqa: BLE001
            error_box.append(f"{type(exc).__name__}: {exc}")
            log.exception("生成失败 conversation=%s message=%s", conv_id, assistant_id)
            finalize(stopped=False)
            yield "error", {"message": error_box[0]}
            return
        finally:
            finalize(stopped=False)             # 兜底：GeneratorExit 等

        latency = int((time.perf_counter() - started) * 1000)
        yield "done", {"message_id": assistant_id, "latency_ms": latency,
                       "first_token_ms": first_token_ms, "chars": len("".join(parts)),
                       "stopped": False}

    # ---------- 准备：会话 / 消息 / 上下文 ----------
    def _prepare(self, req: ChatRequest, user_id: int, permissions: frozenset[str],
                 is_superuser: bool):
        with SessionLocal() as db:
            if req.conversation_id:
                conv = repo.get_conversation(db, req.conversation_id, owner_id=user_id)
                if conv is None:
                    raise ValueError("会话不存在")
            else:
                title = (req.content or "新会话").strip().replace("\n", " ")[:24] or "新会话"
                conv = repo.create_conversation(db, title=title, model=req.model or settings.llm_model,
                                                use_kb=bool(req.use_kb), owner_id=user_id)

            question = (req.content or "").strip()
            if req.edit_message_id:
                if not question:
                    raise ValueError("编辑内容不能为空")
                if not repo.delete_from_message(db, conv.id, req.edit_message_id, commit=False):
                    raise ValueError("要编辑的消息不存在或不是用户消息")
                repo.add_message(db, conv.id, "user", question, commit=False)
                db.commit()   # 删旧分支 + 插入新问题放在同一事务
            elif req.regenerate:
                repo.delete_last_assistant(db, conv.id)
                last = repo.last_user_message(db, conv.id)
                if last is None:
                    raise ValueError("没有可重答的用户消息")
                question = last.content
            elif not question:
                raise ValueError("content 不能为空")
            else:
                repo.add_message(db, conv.id, "user", question)

            model = req.model or conv.model or settings.llm_model
            use_kb = req.use_kb if req.use_kb is not None else conv.use_kb
            if use_kb and not is_superuser and "document:read" not in permissions:
                raise ValueError("缺少权限：document:read")
            repo.update_conversation(db, conv, model=model, use_kb=use_kb)

            # 会话是提前建好的（标题仍是“新会话”）时，用首条消息补一个可读标题
            if not req.regenerate and conv.title in ("新会话", ""):
                repo.update_conversation(db, conv, title=question.replace("\n", " ")[:24] or "新会话")
            assistant = repo.add_message(db, conv.id, "assistant", "", model=model)
            messages = self._build_context(db, conv.id)
            return conv.id, conv.title, question, model, use_kb, assistant.id, messages

    def _build_context(self, db, conversation_id: str) -> list[dict]:
        history = [m for m in repo.list_messages(db, conversation_id)
                   if m.role in ("user", "assistant") and m.content.strip()]
        history = history[-settings.max_context_messages:]
        picked: list[dict] = []
        used = 0
        for m in reversed(history):
            used += len(m.content)
            if used > settings.history_char_limit and picked:
                break
            picked.append({"role": m.role, "content": m.content})
        picked.reverse()
        return [{"role": "system", "content": SYSTEM_PROMPT}, *picked]
