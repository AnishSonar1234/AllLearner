"""Learning roadmap schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.skill import LearningResource


class RoadmapTask(BaseModel):
    id: str
    title: str
    completed: bool = False


class RoadmapStage(BaseModel):
    id: str
    title: str
    duration: str
    focus: list[str] = Field(default_factory=list)
    tasks: list[RoadmapTask] = Field(default_factory=list)
    resources: list[LearningResource] = Field(default_factory=list)


class RoadmapGenerateRequest(BaseModel):
    target_role: str = Field(min_length=1, max_length=120)
    current_skills: list[str] = Field(default_factory=list, max_length=50)
    hours_per_week: int = Field(default=6, ge=1, le=40)


class RoadmapOut(BaseModel):
    id: UUID | None = None
    target_role: str
    summary: str
    stages: list[RoadmapStage]
    total_tasks: int
    completed_tasks: int
    progress_pct: int = Field(ge=0, le=100)
    created_at: datetime | None = None
    updated_at: datetime | None = None
    persisted: bool = False


class RoadmapTaskUpdate(BaseModel):
    completed: bool


class RoadmapListResponse(BaseModel):
    items: list[RoadmapOut]
    total: int
