"""Neon/SQLAlchemy conversation persistence with strict per-user ownership validation."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ChatConversation, ChatMessageRecord
from app.schemas.assistant import ChatMessage


class ConversationNotFoundError(LookupError):
    """Raised when a conversation does not exist or is not owned by the user."""


def derive_conversation_title(message: str, max_len: int = 72) -> str:
    cleaned = " ".join((message or "").strip().split())
    if not cleaned:
        return "New conversation"
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 3].rstrip() + "..."


async def create_conversation(
    session: AsyncSession,
    *,
    user_id: UUID,
    title: str = "New conversation",
    context_metadata: dict[str, Any] | None = None,
) -> ChatConversation:
    now = datetime.now(UTC)
    conv = ChatConversation(
        user_id=user_id,
        title=(title or "New conversation").strip()[:160] or "New conversation",
        context_metadata=dict(context_metadata or {}),
        last_message_at=now,
    )
    session.add(conv)
    await session.commit()
    await session.refresh(conv)
    return conv


async def get_conversation_owned(
    session: AsyncSession,
    *,
    conversation_id: UUID,
    user_id: UUID,
) -> ChatConversation:
    conv = (
        await session.execute(
            select(ChatConversation).where(
                ChatConversation.id == conversation_id,
                ChatConversation.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise ConversationNotFoundError("Conversation not found.")
    return conv


async def list_conversations(
    session: AsyncSession,
    *,
    user_id: UUID,
    limit: int = 50,
) -> list[tuple[ChatConversation, int]]:
    convs = (
        await session.execute(
            select(ChatConversation)
            .where(ChatConversation.user_id == user_id)
            .order_by(ChatConversation.last_message_at.desc())
            .limit(max(1, min(100, limit)))
        )
    ).scalars().all()
    if not convs:
        return []

    conv_ids = [c.id for c in convs]
    counts_rows = (
        await session.execute(
            select(
                ChatMessageRecord.conversation_id,
                func.count(ChatMessageRecord.id),
            )
            .where(
                ChatMessageRecord.user_id == user_id,
                ChatMessageRecord.conversation_id.in_(conv_ids),
            )
            .group_by(ChatMessageRecord.conversation_id)
        )
    ).all()
    counts = {cid: int(cnt) for cid, cnt in counts_rows}
    return [(conv, counts.get(conv.id, 0)) for conv in convs]


async def get_conversation_messages(
    session: AsyncSession,
    *,
    conversation_id: UUID,
    user_id: UUID,
) -> list[ChatMessageRecord]:
    # Enforce ownership check first so messages can never be read cross-user.
    await get_conversation_owned(session, conversation_id=conversation_id, user_id=user_id)
    rows = (
        await session.execute(
            select(ChatMessageRecord)
            .where(
                ChatMessageRecord.conversation_id == conversation_id,
                ChatMessageRecord.user_id == user_id,
            )
            .order_by(ChatMessageRecord.created_at.asc())
        )
    ).scalars().all()
    return list(rows)


async def get_recent_chat_history(
    session: AsyncSession,
    *,
    conversation_id: UUID,
    user_id: UUID,
    limit: int = 12,
) -> list[ChatMessage]:
    rows = (
        await session.execute(
            select(ChatMessageRecord)
            .where(
                ChatMessageRecord.conversation_id == conversation_id,
                ChatMessageRecord.user_id == user_id,
            )
            .order_by(ChatMessageRecord.created_at.desc())
            .limit(max(1, limit))
        )
    ).scalars().all()
    return [
        ChatMessage(role="assistant" if r.role == "assistant" else "user", content=r.content)
        for r in reversed(rows)
    ]


async def rename_conversation(
    session: AsyncSession,
    *,
    conversation_id: UUID,
    user_id: UUID,
    title: str,
) -> ChatConversation:
    conv = await get_conversation_owned(
        session, conversation_id=conversation_id, user_id=user_id
    )
    conv.title = title.strip()[:160] or conv.title
    await session.commit()
    await session.refresh(conv)
    return conv


async def delete_conversation(
    session: AsyncSession,
    *,
    conversation_id: UUID,
    user_id: UUID,
) -> None:
    conv = await get_conversation_owned(
        session, conversation_id=conversation_id, user_id=user_id
    )
    await session.delete(conv)
    await session.commit()


async def append_message(
    session: AsyncSession,
    *,
    conversation: ChatConversation,
    user_id: UUID,
    role: str,
    content: str,
    mode: str | None = None,
    model: str | None = None,
    sources: list[dict[str, Any]] | None = None,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
    total_tokens: int | None = None,
) -> ChatMessageRecord:
    if conversation.user_id != user_id:
        raise ConversationNotFoundError("Conversation not found.")
    now = datetime.now(UTC)
    record = ChatMessageRecord(
        conversation_id=conversation.id,
        user_id=user_id,
        role=role,
        content=content,
        mode=mode,
        model=model,
        sources=list(sources or []),
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        created_at=now,
    )
    session.add(record)
    conversation.last_message_at = now
    await session.commit()
    await session.refresh(record)
    return record
