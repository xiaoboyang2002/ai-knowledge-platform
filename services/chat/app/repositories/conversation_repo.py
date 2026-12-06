"""会话 / 消息数据访问层。"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.orm import Conversation, Message


def _touch(conv: Conversation) -> None:
    conv.updated_at = datetime.now(timezone.utc)


def list_conversations(db: Session, owner_id: int) -> list[tuple[Conversation, int]]:
    rows = db.execute(
        select(Conversation, func.count(Message.id))
        .outerjoin(Message, Message.conversation_id == Conversation.id)
        .where(Conversation.owner_id == owner_id)
        .group_by(Conversation.id)
        .order_by(Conversation.updated_at.desc())
    ).all()
    return [(c, n) for c, n in rows]


def get_conversation(db: Session, conversation_id: str, owner_id: int | None = None) -> Conversation | None:
    conv = db.get(Conversation, conversation_id)
    if conv is None:
        return None
    if owner_id is not None and conv.owner_id != owner_id:
        return None
    return conv


def create_conversation(db: Session, title: str = "新会话", model: str = "",
                        use_kb: bool = False, owner_id: int | None = None) -> Conversation:
    conv = Conversation(title=title or "新会话", model=model, use_kb=use_kb, owner_id=owner_id)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def update_conversation(db: Session, conv: Conversation, *, title: str | None = None,
                        model: str | None = None, use_kb: bool | None = None) -> Conversation:
    if title is not None:
        conv.title = title or conv.title
    if model is not None:
        conv.model = model
    if use_kb is not None:
        conv.use_kb = use_kb
    _touch(conv)
    db.commit()
    db.refresh(conv)
    return conv


def delete_conversation(db: Session, conv: Conversation) -> None:
    db.delete(conv)
    db.commit()


def add_message(db: Session, conversation_id: str, role: str, content: str, *,
                model: str | None = None, sources: list | None = None,
                latency_ms: int | None = None, first_token_ms: int | None = None,
                stopped: bool = False, commit: bool = True) -> Message:
    msg = Message(
        conversation_id=conversation_id, role=role, content=content, model=model,
        sources=json.dumps(sources, ensure_ascii=False) if sources else None,
        latency_ms=latency_ms, first_token_ms=first_token_ms, stopped=stopped,
    )
    db.add(msg)
    if commit:
        db.commit()
        db.refresh(msg)
    else:
        db.flush()
    return msg


def update_message(db: Session, message_id: str, *, content: str | None = None,
                   sources: list | None = None, latency_ms: int | None = None,
                   first_token_ms: int | None = None, stopped: bool | None = None) -> Message | None:
    msg = db.get(Message, message_id)
    if msg is None:
        return None
    if content is not None:
        msg.content = content
    if sources is not None:
        msg.sources = json.dumps(sources, ensure_ascii=False)
    if latency_ms is not None:
        msg.latency_ms = latency_ms
    if first_token_ms is not None:
        msg.first_token_ms = first_token_ms
    if stopped is not None:
        msg.stopped = stopped
    db.commit()
    db.refresh(msg)
    return msg


def list_messages(db: Session, conversation_id: str) -> list[Message]:
    return list(db.scalars(
        select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at, Message.id)
    ))


def last_user_message(db: Session, conversation_id: str) -> Message | None:
    return db.scalars(
        select(Message).where(Message.conversation_id == conversation_id, Message.role == "user")
        .order_by(Message.created_at.desc(), Message.id.desc()).limit(1)
    ).first()


def delete_last_assistant(db: Session, conversation_id: str) -> bool:
    msg = db.scalars(
        select(Message).where(Message.conversation_id == conversation_id, Message.role == "assistant")
        .order_by(Message.created_at.desc(), Message.id.desc()).limit(1)
    ).first()
    if msg is None:
        return False
    db.delete(msg)
    db.commit()
    return True


def delete_message(db: Session, message_id: str) -> None:
    msg = db.get(Message, message_id)
    if msg is not None:
        db.delete(msg)
        db.commit()


def delete_from_message(db: Session, conversation_id: str, message_id: str,
                        commit: bool = True) -> bool:
    """从指定用户消息开始（含）删除其后所有消息，用于“编辑后重发”。"""
    msgs = list_messages(db, conversation_id)
    idx = next((i for i, m in enumerate(msgs) if m.id == message_id), None)
    if idx is None or msgs[idx].role != "user":
        return False
    for m in msgs[idx:]:
        db.delete(m)
    if commit:
        db.commit()
    else:
        db.flush()
    return True
