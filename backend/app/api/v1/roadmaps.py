"""Learning roadmap endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, OptionalDbSession
from app.db.models import Profile, Roadmap
from app.schemas.roadmap import (
    RoadmapGenerateRequest,
    RoadmapListResponse,
    RoadmapOut,
    RoadmapStage,
    RoadmapTaskUpdate,
)
from app.services.profile_service import get_or_create_profile
from app.services.roadmap_service import build_roadmap

router = APIRouter(prefix="/roadmaps", tags=["roadmaps"])


def _roadmap_out(roadmap: Roadmap | None, plan: dict | None = None) -> RoadmapOut:
    if roadmap is not None:
        stages = [RoadmapStage.model_validate(item) for item in roadmap.items or []]
        target_role = roadmap.target_role
        summary = roadmap.summary
        created_at = roadmap.created_at
        updated_at = roadmap.updated_at
        roadmap_id = roadmap.id
        persisted = True
    else:
        plan = plan or {"target_role": "", "summary": "", "stages": []}
        stages = [RoadmapStage.model_validate(item) for item in plan["stages"]]
        target_role = plan["target_role"]
        summary = plan["summary"]
        created_at = None
        updated_at = None
        roadmap_id = None
        persisted = False

    total_tasks = sum(len(stage.tasks) for stage in stages)
    completed_tasks = sum(1 for stage in stages for task in stage.tasks if task.completed)
    progress = round((completed_tasks / total_tasks) * 100) if total_tasks else 0
    return RoadmapOut(
        id=roadmap_id,
        target_role=target_role,
        summary=summary,
        stages=stages,
        total_tasks=total_tasks,
        completed_tasks=completed_tasks,
        progress_pct=progress,
        created_at=created_at,
        updated_at=updated_at,
        persisted=persisted,
    )


@router.post("/generate", response_model=RoadmapOut, summary="Generate a learning roadmap")
async def generate(
    payload: RoadmapGenerateRequest,
    user: CurrentUser,
    session: OptionalDbSession,
) -> RoadmapOut:
    profile: Profile | None = None
    current_skills = list(payload.current_skills)
    if session is not None:
        profile = await get_or_create_profile(session, user)
        if not current_skills:
            current_skills = list(profile.skills or [])

    plan = build_roadmap(payload.target_role, current_skills, payload.hours_per_week)

    if session is not None and profile is not None:
        roadmap = Roadmap(
            user_id=user.id,
            target_role=plan["target_role"],
            summary=plan["summary"],
            items=plan["stages"],
        )
        session.add(roadmap)
        await session.commit()
        await session.refresh(roadmap)
        return _roadmap_out(roadmap)

    return _roadmap_out(None, plan)


@router.get("", response_model=RoadmapListResponse, summary="List recent roadmaps")
async def list_roadmaps(
    user: CurrentUser,
    session: DbSession,
    limit: int = Query(default=10, ge=1, le=50),
) -> RoadmapListResponse:
    rows = (
        await session.execute(
            select(Roadmap)
            .where(Roadmap.user_id == user.id)
            .order_by(Roadmap.updated_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    items = [_roadmap_out(row) for row in rows]
    return RoadmapListResponse(items=items, total=len(items))


@router.get("/latest", response_model=RoadmapOut, summary="Get the latest roadmap")
async def latest_roadmap(user: CurrentUser, session: DbSession) -> RoadmapOut:
    row = (
        await session.execute(
            select(Roadmap)
            .where(Roadmap.user_id == user.id)
            .order_by(Roadmap.updated_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No roadmap yet")
    return _roadmap_out(row)


@router.patch(
    "/{roadmap_id}/tasks/{task_id}",
    response_model=RoadmapOut,
    summary="Update a roadmap task",
)
async def update_task(
    roadmap_id: UUID,
    task_id: str,
    payload: RoadmapTaskUpdate,
    user: CurrentUser,
    session: DbSession,
) -> RoadmapOut:
    roadmap = (
        await session.execute(
            select(Roadmap).where(Roadmap.id == roadmap_id, Roadmap.user_id == user.id)
        )
    ).scalar_one_or_none()
    if roadmap is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap not found")

    found = False
    new_stages: list[dict] = []
    for stage in roadmap.items or []:
        new_stage = {**stage, "tasks": []}
        for task in stage.get("tasks", []):
            new_task = dict(task)
            if task.get("id") == task_id:
                new_task["completed"] = payload.completed
                found = True
            new_stage["tasks"].append(new_task)
        new_stages.append(new_stage)

    if not found:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    roadmap.items = new_stages
    await session.commit()
    await session.refresh(roadmap)
    return _roadmap_out(roadmap)


@router.delete("/{roadmap_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a roadmap")
async def delete_roadmap(roadmap_id: UUID, user: CurrentUser, session: DbSession) -> None:
    roadmap = (
        await session.execute(
            select(Roadmap).where(Roadmap.id == roadmap_id, Roadmap.user_id == user.id)
        )
    ).scalar_one_or_none()
    if roadmap is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap not found")
    await session.delete(roadmap)
    await session.commit()
