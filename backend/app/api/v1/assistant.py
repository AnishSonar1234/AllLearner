"""AI Career Assistant, conversation history, RAG, and resume improvement endpoints."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, OptionalDbSession
from app.core.config import get_settings
from app.db.models import Application, ChatMessageRecord, Job, JobMatchResult, SavedJob
from app.schemas.assistant import (
    AssistantChatRequest,
    AssistantChatResponse,
    ContextJobOption,
    ContextJobsResponse,
    ConversationCreateRequest,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationMessageOut,
    ConversationSummaryOut,
    ConversationUpdateRequest,
    RagReindexResponse,
    RagSearchRequest,
    RagSearchResponse,
    RagStatusResponse,
    ResumeImproveRequest,
    ResumeImproveResponse,
    SourceReference,
    TokenUsageOut,
)
from app.services.assistant_service import (
    get_assistant_reply,
    load_assistant_snapshot,
    stream_assistant_reply,
)
from app.services.conversation_service import (
    ConversationNotFoundError,
    append_message,
    create_conversation,
    delete_conversation,
    derive_conversation_title,
    get_conversation_messages,
    get_conversation_owned,
    get_recent_chat_history,
    list_conversations,
    rename_conversation,
)
from app.services.embedding_service import get_embedding_provider
from app.services.groq_service import TokenUsage
from app.services.rag_service import retrieve_career_context, sync_user_rag_index
from app.services.resume_improver_service import improve_resume_section
from app.services.vector_store import detect_pgvector_support, get_vector_store

router = APIRouter(prefix="/assistant", tags=["assistant"])


def _message_to_out(record: ChatMessageRecord) -> ConversationMessageOut:
    usage = None
    if (
        record.prompt_tokens is not None
        or record.completion_tokens is not None
        or record.total_tokens is not None
    ):
        usage = TokenUsageOut(
            prompt_tokens=record.prompt_tokens or 0,
            completion_tokens=record.completion_tokens or 0,
            total_tokens=record.total_tokens or 0,
        )
    sources = [
        SourceReference.model_validate(item)
        for item in (record.sources or [])
        if isinstance(item, dict)
    ]
    return ConversationMessageOut(
        id=record.id,
        role="assistant" if record.role == "assistant" else "user",
        content=record.content,
        mode=record.mode,
        model=record.model,
        sources=sources,
        usage=usage,
        created_at=record.created_at,
    )


async def _resolve_conversation_for_chat(
    session: DbSession | None,
    *,
    user_id: UUID,
    payload: AssistantChatRequest,
) -> tuple[Any | None, AssistantChatRequest]:
    if session is None:
        return None, payload

    conversation = None
    if payload.conversation_id:
        try:
            conv_uuid = UUID(payload.conversation_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            ) from exc
        try:
            conversation = await get_conversation_owned(
                session, conversation_id=conv_uuid, user_id=user_id
            )
        except ConversationNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            ) from exc
        # Hydrate history from DB when caller didn't supply explicit turns.
        if not payload.history:
            db_history = await get_recent_chat_history(
                session, conversation_id=conversation.id, user_id=user_id, limit=12
            )
            payload = payload.model_copy(update={"history": db_history})
    else:
        conversation = await create_conversation(
            session,
            user_id=user_id,
            title=derive_conversation_title(payload.message),
            context_metadata={
                "target_role": payload.context.target_role,
                "resume_id": payload.context.resume_id,
                "job_id": payload.context.job_id,
            },
        )
    return conversation, payload


@router.post("/chat", response_model=AssistantChatResponse, summary="Chat with the career assistant")
async def chat(
    payload: AssistantChatRequest,
    user: CurrentUser,
    session: OptionalDbSession,
) -> AssistantChatResponse:
    settings = get_settings()
    conversation, resolved_payload = await _resolve_conversation_for_chat(
        session, user_id=user.id, payload=payload
    )

    snapshot = await load_assistant_snapshot(
        session,
        user_id=user.id,
        context=resolved_payload.context,
        query=resolved_payload.message,
        settings=settings,
        use_rag=resolved_payload.use_rag,
    )
    reply = await get_assistant_reply(resolved_payload, settings, snapshot=snapshot)

    if session is not None and conversation is not None:
        await append_message(
            session,
            conversation=conversation,
            user_id=user.id,
            role="user",
            content=resolved_payload.message,
        )
        usage_dict = reply.get("usage") or {}
        await append_message(
            session,
            conversation=conversation,
            user_id=user.id,
            role="assistant",
            content=reply["reply"],
            mode=reply.get("mode"),
            model=reply.get("model"),
            sources=reply.get("sources") or [],
            prompt_tokens=usage_dict.get("prompt_tokens") if usage_dict else None,
            completion_tokens=usage_dict.get("completion_tokens") if usage_dict else None,
            total_tokens=usage_dict.get("total_tokens") if usage_dict else None,
        )
        reply["conversation_id"] = str(conversation.id)
        reply["conversation_title"] = conversation.title

    return AssistantChatResponse.model_validate(reply)


@router.post("/chat/stream", summary="Stream a career assistant reply via SSE")
async def chat_stream(
    payload: AssistantChatRequest,
    user: CurrentUser,
    session: OptionalDbSession,
) -> StreamingResponse:
    settings = get_settings()
    conversation, resolved_payload = await _resolve_conversation_for_chat(
        session, user_id=user.id, payload=payload
    )

    if session is not None and conversation is not None:
        await append_message(
            session,
            conversation=conversation,
            user_id=user.id,
            role="user",
            content=resolved_payload.message,
        )

    snapshot = await load_assistant_snapshot(
        session,
        user_id=user.id,
        context=resolved_payload.context,
        query=resolved_payload.message,
        settings=settings,
        use_rag=resolved_payload.use_rag,
    )

    async def _persist_assistant(
        *,
        reply: str,
        mode: str,
        model: str | None,
        sources: list[dict[str, Any]],
        usage: TokenUsage | None,
    ) -> None:
        if session is None or conversation is None:
            return
        await append_message(
            session,
            conversation=conversation,
            user_id=user.id,
            role="assistant",
            content=reply,
            mode=mode,
            model=model,
            sources=sources,
            prompt_tokens=usage.prompt_tokens if usage else None,
            completion_tokens=usage.completion_tokens if usage else None,
            total_tokens=usage.total_tokens if usage else None,
        )

    return StreamingResponse(
        stream_assistant_reply(
            resolved_payload,
            settings,
            snapshot=snapshot,
            conversation_id=str(conversation.id) if conversation else None,
            conversation_title=conversation.title if conversation else None,
            on_complete=_persist_assistant if conversation is not None else None,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get(
    "/conversations",
    response_model=ConversationListResponse,
    summary="List the authenticated user's conversations",
)
async def get_conversations(
    user: CurrentUser,
    session: DbSession,
) -> ConversationListResponse:
    rows = await list_conversations(session, user_id=user.id)
    items = [
        ConversationSummaryOut(
            id=conv.id,
            title=conv.title,
            message_count=count,
            last_message_at=conv.last_message_at,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
        )
        for conv, count in rows
    ]
    return ConversationListResponse(items=items, total=len(items))


@router.post(
    "/conversations",
    response_model=ConversationSummaryOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new conversation",
)
async def post_conversation(
    payload: ConversationCreateRequest,
    user: CurrentUser,
    session: DbSession,
) -> ConversationSummaryOut:
    conv = await create_conversation(
        session,
        user_id=user.id,
        title=payload.title,
        context_metadata=payload.context_metadata,
    )
    return ConversationSummaryOut(
        id=conv.id,
        title=conv.title,
        message_count=0,
        last_message_at=conv.last_message_at,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailResponse,
    summary="Fetch a conversation and its full message history",
)
async def get_conversation(
    conversation_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> ConversationDetailResponse:
    try:
        conv = await get_conversation_owned(
            session, conversation_id=conversation_id, user_id=user.id
        )
        messages = await get_conversation_messages(
            session, conversation_id=conversation_id, user_id=user.id
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found."
        ) from exc

    return ConversationDetailResponse(
        id=conv.id,
        title=conv.title,
        context_metadata=dict(conv.context_metadata or {}),
        last_message_at=conv.last_message_at,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[_message_to_out(m) for m in messages],
    )


@router.patch(
    "/conversations/{conversation_id}",
    response_model=ConversationSummaryOut,
    summary="Rename a conversation owned by the current user",
)
async def patch_conversation(
    conversation_id: UUID,
    payload: ConversationUpdateRequest,
    user: CurrentUser,
    session: DbSession,
) -> ConversationSummaryOut:
    try:
        conv = await rename_conversation(
            session,
            conversation_id=conversation_id,
            user_id=user.id,
            title=payload.title,
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found."
        ) from exc
    msgs = await get_conversation_messages(
        session, conversation_id=conversation_id, user_id=user.id
    )
    return ConversationSummaryOut(
        id=conv.id,
        title=conv.title,
        message_count=len(msgs),
        last_message_at=conv.last_message_at,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a conversation and all of its messages",
)
async def remove_conversation(
    conversation_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Response:
    try:
        await delete_conversation(
            session, conversation_id=conversation_id, user_id=user.id
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found."
        ) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/resume-improve",
    response_model=ResumeImproveResponse,
    summary="Improve a selected resume section without fabricating qualifications",
)
async def resume_improve(
    payload: ResumeImproveRequest,
    user: CurrentUser,
    session: OptionalDbSession,
) -> ResumeImproveResponse:
    return await improve_resume_section(
        payload,
        get_settings(),
        session=session,
        user_id=user.id,
    )


@router.get(
    "/rag/status",
    response_model=RagStatusResponse,
    summary="Report vector store backend, embedding config, and indexed chunk count",
)
async def rag_status(
    user: CurrentUser,
    session: DbSession,
) -> RagStatusResponse:
    settings = get_settings()
    pgvec = await detect_pgvector_support(session)
    store = await get_vector_store(session, settings)
    provider = get_embedding_provider(settings)
    count = await store.count_user_chunks(user.id)
    return RagStatusResponse(
        backend=store.backend_name,
        pgvector_available=pgvec,
        embedding_provider=provider.provider_name,
        embedding_model=provider.model_name,
        embedding_dimensions=provider.dimensions,
        indexed_chunks=count,
    )


@router.post(
    "/rag/reindex",
    response_model=RagReindexResponse,
    summary="Rebuild the authenticated user's RAG vector index",
)
async def rag_reindex(
    user: CurrentUser,
    session: DbSession,
) -> RagReindexResponse:
    settings = get_settings()
    store, provider, count = await sync_user_rag_index(
        session, user_id=user.id, settings=settings, force=True
    )
    return RagReindexResponse(
        backend=store.backend_name,
        embedding_provider=provider.provider_name,
        embedding_model=provider.model_name,
        indexed_chunks=count,
    )


@router.post(
    "/rag/search",
    response_model=RagSearchResponse,
    summary="Run semantic RAG retrieval scoped to the authenticated user",
)
async def rag_search(
    payload: RagSearchRequest,
    user: CurrentUser,
    session: DbSession,
) -> RagSearchResponse:
    settings = get_settings()
    result = await retrieve_career_context(
        session,
        user_id=user.id,
        query=payload.query,
        settings=settings,
        top_k=payload.top_k,
    )
    sources = [
        SourceReference.model_validate(chunk.to_source_dict())
        for chunk in result.chunks
        if not payload.source_types or chunk.source_type in payload.source_types
    ]
    return RagSearchResponse(
        query=payload.query,
        backend=result.backend,
        embedding_provider=result.embedding_provider,
        embedding_model=result.embedding_model,
        indexed_chunks=result.indexed_chunks,
        sources=sources,
    )


@router.get(
    "/context-jobs",
    response_model=ContextJobsResponse,
    summary="List the user's saved, recommended, and tracked jobs for assistant comparison",
)
async def list_context_jobs(
    user: CurrentUser,
    session: DbSession,
) -> ContextJobsResponse:
    seen: dict[str, ContextJobOption] = {}

    app_rows = (
        await session.execute(
            select(Application, Job)
            .join(Job, Job.id == Application.job_id)
            .where(Application.user_id == user.id)
            .order_by(Application.updated_at.desc())
            .limit(10)
        )
    ).all()
    for app_item, job in app_rows:
        jid = str(job.id)
        seen[jid] = ContextJobOption(
            id=jid,
            title=job.title,
            company=job.company,
            source_tag="Application",
            application_status=app_item.status,
        )

    saved_rows = (
        await session.execute(
            select(SavedJob, Job)
            .join(Job, Job.id == SavedJob.job_id)
            .where(SavedJob.user_id == user.id)
            .order_by(SavedJob.created_at.desc())
            .limit(10)
        )
    ).all()
    for _, job in saved_rows:
        jid = str(job.id)
        if jid in seen:
            continue
        seen[jid] = ContextJobOption(
            id=jid,
            title=job.title,
            company=job.company,
            source_tag="Saved",
        )

    match_rows = (
        await session.execute(
            select(JobMatchResult, Job)
            .join(Job, Job.id == JobMatchResult.job_id)
            .where(JobMatchResult.user_id == user.id)
            .order_by(JobMatchResult.match_score.desc())
            .limit(10)
        )
    ).all()
    for match, job in match_rows:
        jid = str(job.id)
        if jid in seen:
            seen[jid].match_score = match.match_score
            continue
        seen[jid] = ContextJobOption(
            id=jid,
            title=job.title,
            company=job.company,
            source_tag="Match",
            match_score=match.match_score,
        )

    return ContextJobsResponse(items=list(seen.values()))
