"""AI Career Assistant endpoint."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUser
from app.core.config import get_settings
from app.schemas.assistant import AssistantChatRequest, AssistantChatResponse
from app.services.assistant_service import get_assistant_reply, stream_assistant_reply

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/chat", response_model=AssistantChatResponse, summary="Chat with the career assistant")
async def chat(payload: AssistantChatRequest, user: CurrentUser) -> AssistantChatResponse:
    reply = await get_assistant_reply(payload, get_settings())
    return AssistantChatResponse.model_validate(reply)


@router.post("/chat/stream", summary="Stream a career assistant reply via SSE")
async def chat_stream(payload: AssistantChatRequest, user: CurrentUser) -> StreamingResponse:
    return StreamingResponse(
        stream_assistant_reply(payload, get_settings()),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
