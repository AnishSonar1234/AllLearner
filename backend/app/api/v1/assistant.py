"""AI Career Assistant endpoint with persisted resume and profile context."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUser, OptionalDbSession
from app.core.config import get_settings
from app.schemas.assistant import AssistantChatRequest, AssistantChatResponse
from app.services.assistant_service import (
    get_assistant_reply,
    load_assistant_snapshot,
    stream_assistant_reply,
)

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/chat", response_model=AssistantChatResponse, summary="Chat with the career assistant")
async def chat(
    payload: AssistantChatRequest,
    user: CurrentUser,
    session: OptionalDbSession,
) -> AssistantChatResponse:
    snapshot = await load_assistant_snapshot(session, user_id=user.id, context=payload.context)
    reply = await get_assistant_reply(payload, get_settings(), snapshot=snapshot)
    return AssistantChatResponse.model_validate(reply)


@router.post("/chat/stream", summary="Stream a career assistant reply via SSE")
async def chat_stream(
    payload: AssistantChatRequest,
    user: CurrentUser,
    session: OptionalDbSession,
) -> StreamingResponse:
    snapshot = await load_assistant_snapshot(session, user_id=user.id, context=payload.context)
    return StreamingResponse(
        stream_assistant_reply(payload, get_settings(), snapshot=snapshot),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
