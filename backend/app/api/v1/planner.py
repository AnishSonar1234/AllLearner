"""Week 5 AI Skill Gap Analyzer, Verified Courses & Dynamic Learning Planner endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.schemas.planner import (
    CourseListResponse,
    DynamicTopicUpdateResponse,
    LearningRoadmapGenerateRequest,
    LearningRoadmapListResponse,
    LearningRoadmapOut,
    LearningRoadmapRegenerateRequest,
    SkillAnalysisResponse,
    SkillAssessmentBatchRequest,
    SkillAssessmentListResponse,
    SkillAssessmentOut,
    TopicProgressUpdateRequest,
)
from app.services.skill_planner_service import (
    PlannerNotFoundError,
    _hydrate_roadmap,
    analyze_user_skill_gaps,
    delete_learning_roadmap,
    generate_learning_roadmap,
    get_latest_learning_roadmap,
    get_learning_roadmap_owned,
    list_courses,
    list_learning_roadmaps,
    list_user_assessments,
    regenerate_learning_roadmap,
    update_topic_progress_and_adapt,
    upsert_user_assessments,
)

router = APIRouter(prefix="/planner", tags=["planner"])


def _parse_csv_skills(value: str | None) -> list[str] | None:
    if value is None:
        return None
    items = [part.strip() for part in value.split(",") if part.strip()]
    return items or None


def _assessment_out(row) -> SkillAssessmentOut:
    return SkillAssessmentOut(
        id=row.id,
        skill=row.skill,
        proficiency=row.proficiency,
        confidence_score=row.confidence_score,
        source=row.source,
        evidence_notes=row.evidence_notes,
        user_confirmed=row.user_confirmed,
        last_assessed_at=row.last_assessed_at,
    )


@router.get(
    "/skills/analysis",
    response_model=SkillAnalysisResponse,
    summary="Run classified skill gap detection and optional Groq AI analysis",
)
async def get_skill_analysis(
    user: CurrentUser,
    session: DbSession,
    role: str | None = Query(default=None, max_length=120),
    job_id: UUID | None = Query(default=None),
    skills: str | None = Query(default=None, max_length=2000),
    include_ai: bool = Query(default=True),
) -> SkillAnalysisResponse:
    try:
        return await analyze_user_skill_gaps(
            session,
            user_id=user.id,
            settings=get_settings(),
            target_role=role,
            target_job_id=job_id,
            current_skills_override=_parse_csv_skills(skills),
            include_ai=include_ai,
        )
    except PlannerNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get(
    "/skills/assessments",
    response_model=SkillAssessmentListResponse,
    summary="List the authenticated user's saved skill proficiency assessments",
)
async def get_assessments(
    user: CurrentUser,
    session: DbSession,
) -> SkillAssessmentListResponse:
    rows = await list_user_assessments(session, user.id)
    items = [_assessment_out(row) for row in rows]
    return SkillAssessmentListResponse(items=items, total=len(items))


@router.put(
    "/skills/assessments",
    response_model=SkillAssessmentListResponse,
    summary="Confirm or update the user's proficiency levels for one or more skills",
)
async def put_assessments(
    payload: SkillAssessmentBatchRequest,
    user: CurrentUser,
    session: DbSession,
) -> SkillAssessmentListResponse:
    rows = await upsert_user_assessments(session, user.id, payload.assessments)
    items = [_assessment_out(row) for row in rows]
    return SkillAssessmentListResponse(items=items, total=len(items))


@router.get(
    "/courses",
    response_model=CourseListResponse,
    summary="Browse verified official docs, free courses, YouTube resources, tutorials, and projects",
)
async def get_courses(
    user: CurrentUser,
    session: DbSession,
    skill: str | None = Query(default=None, max_length=100),
    resource_type: str | None = Query(default=None, max_length=32),
    difficulty: str | None = Query(default=None, max_length=24),
    q: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=80, ge=1, le=200),
) -> CourseListResponse:
    items = await list_courses(
        session,
        skill=skill,
        resource_type=resource_type,
        difficulty=difficulty,
        query=q,
        limit=limit,
    )
    return CourseListResponse(items=items, total=len(items))


@router.post(
    "/roadmaps/generate",
    response_model=LearningRoadmapOut,
    status_code=status.HTTP_201_CREATED,
    summary="Generate and persist a personalized Week 5 learning roadmap",
)
async def generate_roadmap(
    payload: LearningRoadmapGenerateRequest,
    user: CurrentUser,
    session: DbSession,
) -> LearningRoadmapOut:
    try:
        return await generate_learning_roadmap(
            session,
            user_id=user.id,
            payload=payload,
            settings=get_settings(),
        )
    except PlannerNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get(
    "/roadmaps",
    response_model=LearningRoadmapListResponse,
    summary="List learning roadmaps owned by the authenticated user",
)
async def get_roadmaps(
    user: CurrentUser,
    session: DbSession,
    limit: int = Query(default=20, ge=1, le=50),
) -> LearningRoadmapListResponse:
    items = await list_learning_roadmaps(session, user.id, limit=limit)
    return LearningRoadmapListResponse(items=items, total=len(items))


@router.get(
    "/roadmaps/latest",
    response_model=LearningRoadmapOut,
    summary="Get the authenticated user's active or latest learning roadmap",
)
async def get_latest(
    user: CurrentUser,
    session: DbSession,
) -> LearningRoadmapOut:
    item = await get_latest_learning_roadmap(session, user.id)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No learning roadmap yet.",
        )
    return item


@router.get(
    "/roadmaps/{roadmap_id}",
    response_model=LearningRoadmapOut,
    summary="Get a specific learning roadmap owned by the authenticated user",
)
async def get_roadmap(
    roadmap_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> LearningRoadmapOut:
    try:
        row = await get_learning_roadmap_owned(session, roadmap_id, user.id)
        return await _hydrate_roadmap(session, row)
    except PlannerNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/roadmaps/{roadmap_id}/regenerate",
    response_model=LearningRoadmapOut,
    summary="Regenerate a learning roadmap dynamically around remaining skill gaps",
)
async def regenerate_roadmap(
    roadmap_id: UUID,
    payload: LearningRoadmapRegenerateRequest,
    user: CurrentUser,
    session: DbSession,
) -> LearningRoadmapOut:
    try:
        return await regenerate_learning_roadmap(
            session,
            user_id=user.id,
            roadmap_id=roadmap_id,
            payload=payload,
            settings=get_settings(),
        )
    except PlannerNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch(
    "/roadmaps/{roadmap_id}/modules/{module_id}/topics/{topic_key}",
    response_model=DynamicTopicUpdateResponse,
    summary="Update topic completion, recalculate gaps, and dynamically adjust module priorities",
)
async def patch_topic_progress(
    roadmap_id: UUID,
    module_id: UUID,
    topic_key: str,
    payload: TopicProgressUpdateRequest,
    user: CurrentUser,
    session: DbSession,
) -> DynamicTopicUpdateResponse:
    try:
        return await update_topic_progress_and_adapt(
            session,
            user_id=user.id,
            roadmap_id=roadmap_id,
            module_id=module_id,
            topic_key=topic_key,
            payload=payload,
            settings=get_settings(),
        )
    except PlannerNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete(
    "/roadmaps/{roadmap_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a learning roadmap owned by the authenticated user",
)
async def remove_roadmap(
    roadmap_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Response:
    try:
        await delete_learning_roadmap(session, roadmap_id, user.id)
    except PlannerNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
