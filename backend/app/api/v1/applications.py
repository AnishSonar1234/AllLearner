"""Job application tracker endpoints (strictly scoped to signed-in user)."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.common import MessageResponse
from app.schemas.job import (
    ApplicationCreateRequest,
    ApplicationListResponse,
    ApplicationOut,
    ApplicationUpdateRequest,
)
from app.services.application_service import (
    delete_application_by_id,
    list_applications,
    update_application_by_id,
    upsert_application,
)

router = APIRouter(prefix="/applications", tags=["applications"])


@router.get(
    "",
    response_model=ApplicationListResponse,
    summary="List tracked job applications for the signed-in user",
)
async def get_applications(
    user: CurrentUser,
    session: DbSession,
    status_filter: Literal["saved", "applied", "interviewing", "selected", "rejected"]
    | None = Query(default=None, alias="status"),
) -> ApplicationListResponse:
    result = await list_applications(session, user.id, status_filter=status_filter)
    return ApplicationListResponse(**result)


@router.post(
    "",
    response_model=ApplicationOut,
    status_code=status.HTTP_201_CREATED,
    summary="Track or update an application for a job",
)
async def create_application(
    payload: ApplicationCreateRequest,
    user: CurrentUser,
    session: DbSession,
) -> ApplicationOut:
    created = await upsert_application(
        session,
        user,
        payload.job_id,
        status=payload.status,
        notes=payload.notes,
        applied_at=payload.applied_at,
        interview_date=payload.interview_date,
    )
    if created is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return ApplicationOut(**created)


@router.patch(
    "/{application_id}",
    response_model=ApplicationOut,
    summary="Update application status, dates, or personal notes",
)
async def patch_application(
    application_id: UUID,
    payload: ApplicationUpdateRequest,
    user: CurrentUser,
    session: DbSession,
) -> ApplicationOut:
    updated = await update_application_by_id(
        session,
        user.id,
        application_id,
        status=payload.status,
        notes=payload.notes,
        applied_at=payload.applied_at,
        interview_date=payload.interview_date,
        clear_interview_date=payload.clear_interview_date,
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Application not found"
        )
    return ApplicationOut(**updated)


@router.delete(
    "/{application_id}",
    response_model=MessageResponse,
    summary="Delete a tracked application",
)
async def remove_application(
    application_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> MessageResponse:
    deleted = await delete_application_by_id(session, user.id, application_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Application not found"
        )
    return MessageResponse(message="Application removed")
