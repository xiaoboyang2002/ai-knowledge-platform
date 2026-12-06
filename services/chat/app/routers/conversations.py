"""会话与消息接口。"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.auth import CurrentUser, require_permission
from app.db import get_db
from app.models.schemas import (ConversationCreate, ConversationOut, ConversationUpdate,
                                MessageOut)
from app.repositories import conversation_repo as repo

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


def _conv_out(conv, count: int = 0) -> ConversationOut:
    return ConversationOut(id=conv.id, title=conv.title, model=conv.model, use_kb=conv.use_kb,
                           created_at=conv.created_at, updated_at=conv.updated_at,
                           message_count=count)


def _msg_out(msg) -> MessageOut:
    sources = json.loads(msg.sources) if msg.sources else None
    return MessageOut(id=msg.id, role=msg.role, content=msg.content, sources=sources,
                      model=msg.model, latency_ms=msg.latency_ms,
                      first_token_ms=msg.first_token_ms, stopped=msg.stopped,
                      created_at=msg.created_at)


@router.get("", response_model=list[ConversationOut])
def list_conversations(
    current_user: CurrentUser = Depends(require_permission("chat:use")),
    db: Session = Depends(get_db),
):
    return [_conv_out(c, n) for c, n in repo.list_conversations(db, current_user.id)]


@router.post("", response_model=ConversationOut)
def create_conversation(
    body: ConversationCreate,
    current_user: CurrentUser = Depends(require_permission("chat:use")),
    db: Session = Depends(get_db),
):
    conv = repo.create_conversation(db, title=body.title, model=body.model or "",
                                    use_kb=body.use_kb, owner_id=current_user.id)
    return _conv_out(conv)


@router.get("/{conversation_id}", response_model=ConversationOut)
def get_conversation(
    conversation_id: str,
    current_user: CurrentUser = Depends(require_permission("chat:use")),
    db: Session = Depends(get_db),
):
    conv = repo.get_conversation(db, conversation_id, owner_id=current_user.id)
    if conv is None:
        raise HTTPException(404, "会话不存在")
    return _conv_out(conv, len(conv.messages))


@router.patch("/{conversation_id}", response_model=ConversationOut)
def update_conversation(
    conversation_id: str,
    body: ConversationUpdate,
    current_user: CurrentUser = Depends(require_permission("chat:use")),
    db: Session = Depends(get_db),
):
    conv = repo.get_conversation(db, conversation_id, owner_id=current_user.id)
    if conv is None:
        raise HTTPException(404, "会话不存在")
    conv = repo.update_conversation(db, conv, title=body.title, model=body.model,
                                   use_kb=body.use_kb)
    return _conv_out(conv, len(conv.messages))


@router.delete("/{conversation_id}", status_code=204)
def delete_conversation(
    conversation_id: str,
    current_user: CurrentUser = Depends(require_permission("chat:use")),
    db: Session = Depends(get_db),
):
    conv = repo.get_conversation(db, conversation_id, owner_id=current_user.id)
    if conv is None:
        raise HTTPException(404, "会话不存在")
    repo.delete_conversation(db, conv)
    return Response(status_code=204)


@router.get("/{conversation_id}/messages", response_model=list[MessageOut])
def list_messages(
    conversation_id: str,
    current_user: CurrentUser = Depends(require_permission("chat:use")),
    db: Session = Depends(get_db),
):
    conv = repo.get_conversation(db, conversation_id, owner_id=current_user.id)
    if conv is None:
        raise HTTPException(404, "会话不存在")
    return [_msg_out(m) for m in repo.list_messages(db, conversation_id)]
