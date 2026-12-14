"""AI career assistant schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class AssistantContext(BaseModel):
    target_role: str | None = Field(default=None, max_length=120)
    skills: list[str] = Field(default_factory=list, max_length=50)
    recent_resume_score: int | None = Field(default=None, ge=0, le=100)
    resume_id: str | None = Field(default=None, max_length=64)
    job_title: str | None = Field(default=None, max_length=160)
    job_description: str | None = Field(default=None, max_length=6000)
    resume_text: str | None = Field(default=None, max_length=20000)


class AssistantChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=20)
    context: AssistantContext = Field(default_factory=AssistantContext)


class AssistantChatResponse(BaseModel):
    reply: str
    mode: Literal["ai", "guided"]
    suggested_prompts: list[str] = Field(default_factory=list)
    disclaimer: str
