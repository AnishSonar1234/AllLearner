"""AI Career Assistant endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser
from app.core.config import get_settings
from app.schemas.assistant import AssistantChatRequest, AssistantChatResponse
from app.services.assistant_service import get_assistant_reply

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/chat", response_model=AssistantChatResponse, summary="Chat with the career assistant")
async def chat(payload: AssistantChatRequest, user: CurrentUser) -> AssistantChatResponse:
    reply = await get_assistant_reply(payload, get_settings())
    return AssistantChatResponse.model_validate(reply)
