"""AI career assistant, conversation history, RAG, and resume improvement schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class TokenUsageOut(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class SourceReference(BaseModel):
    ref: str
    source_type: str
    source_id: str = ""
    source_label: str
    snippet: str
    score: float = 0.0
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class AssistantContext(BaseModel):
    target_role: str | None = Field(default=None, max_length=120)
    skills: list[str] = Field(default_factory=list, max_length=50)
    recent_resume_score: int | None = Field(default=None, ge=0, le=100)
    resume_id: str | None = Field(default=None, max_length=64)
    job_id: str | None = Field(default=None, max_length=64)
    job_title: str | None = Field(default=None, max_length=160)
    job_description: str | None = Field(default=None, max_length=6000)
    resume_text: str | None = Field(default=None, max_length=20000)


class AssistantChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=20)
    context: AssistantContext = Field(default_factory=AssistantContext)
    conversation_id: str | None = Field(default=None, max_length=64)
    use_rag: bool = True
    model: str | None = Field(default=None, max_length=120)


class AssistantChatResponse(BaseModel):
    reply: str
    mode: Literal["ai", "guided"]
    suggested_prompts: list[str] = Field(default_factory=list)
    disclaimer: str
    conversation_id: str | None = None
    conversation_title: str | None = None
    model: str | None = None
    usage: TokenUsageOut | None = None
    sources: list[SourceReference] = Field(default_factory=list)
    rag_backend: str | None = None


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="New conversation", min_length=1, max_length=160)
    context_metadata: dict[str, Any] = Field(default_factory=dict)


class ConversationUpdateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)


class ConversationMessageOut(BaseModel):
    id: UUID
    role: Literal["user", "assistant"]
    content: str
    mode: str | None = None
    model: str | None = None
    sources: list[SourceReference] = Field(default_factory=list)
    usage: TokenUsageOut | None = None
    created_at: datetime


class ConversationSummaryOut(BaseModel):
    id: UUID
    title: str
    message_count: int = 0
    last_message_at: datetime
    created_at: datetime
    updated_at: datetime


class ConversationListResponse(BaseModel):
    items: list[ConversationSummaryOut] = Field(default_factory=list)
    total: int = 0


class ConversationDetailResponse(BaseModel):
    id: UUID
    title: str
    context_metadata: dict[str, Any] = Field(default_factory=dict)
    last_message_at: datetime
    created_at: datetime
    updated_at: datetime
    messages: list[ConversationMessageOut] = Field(default_factory=list)


ResumeImproveAction = Literal["rewrite", "grammar", "achievement", "keywords", "project"]
ResumeSectionType = Literal["summary", "experience", "projects", "skills", "education", "other"]


class ResumeImproveRequest(BaseModel):
    section_type: ResumeSectionType = "experience"
    action: ResumeImproveAction = "rewrite"
    content: str = Field(min_length=10, max_length=6000)
    target_role: str | None = Field(default=None, max_length=120)
    job_id: str | None = Field(default=None, max_length=64)
    job_description: str | None = Field(default=None, max_length=6000)
    model: str | None = Field(default=None, max_length=120)


class ResumeImproveResponse(BaseModel):
    section_type: ResumeSectionType
    action: ResumeImproveAction
    original_text: str
    improved_text: str
    changes_made: list[str] = Field(default_factory=list)
    added_keywords: list[str] = Field(default_factory=list)
    suggested_keywords: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    mode: Literal["ai", "guided"]
    model: str | None = None
    usage: TokenUsageOut | None = None
    disclaimer: str


class RagSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=6, ge=1, le=20)
    source_types: list[str] | None = None


class RagSearchResponse(BaseModel):
    query: str
    backend: str
    embedding_provider: str
    embedding_model: str
    indexed_chunks: int
    sources: list[SourceReference] = Field(default_factory=list)


class RagReindexResponse(BaseModel):
    backend: str
    embedding_provider: str
    embedding_model: str
    indexed_chunks: int


class RagStatusResponse(BaseModel):
    backend: str
    pgvector_available: bool
    embedding_provider: str
    embedding_model: str
    embedding_dimensions: int
    indexed_chunks: int


class ContextJobOption(BaseModel):
    id: str
    title: str
    company: str
    source_tag: str
    match_score: int | None = None
    application_status: str | None = None


class ContextJobsResponse(BaseModel):
    items: list[ContextJobOption] = Field(default_factory=list)
