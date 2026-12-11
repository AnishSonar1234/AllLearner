"""Progress analytics schemas."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.schemas.calendar import CalendarEventOut


class ResumeStatsSummary(BaseModel):
    count: int = 0
    best_score: int = 0
    latest_score: int = 0
    latest_at: datetime | None = None


class RoadmapStatsSummary(BaseModel):
    active: bool = False
    target_role: str = ""
    total_tasks: int = 0
    completed_tasks: int = 0
    progress_pct: int = 0


class CalendarStatsSummary(BaseModel):
    upcoming_count: int = 0
    next_event: CalendarEventOut | None = None


class ActivityPoint(BaseModel):
    label: str
    start_date: date
    resumes: int = 0
    events: int = 0
    roadmaps: int = 0
    total: int = 0


class ScorePoint(BaseModel):
    label: str
    score: int
    date: datetime


class SkillCategoryPoint(BaseModel):
    category: str
    count: int


class DashboardSummary(BaseModel):
    profile_completion: int = Field(ge=0, le=100)
    skills_tracked: int
    target_role: str
    resume: ResumeStatsSummary
    roadmap: RoadmapStatsSummary
    calendar: CalendarStatsSummary
    activity: list[ActivityPoint]
    ats_trend: list[ScorePoint]
    skill_breakdown: list[SkillCategoryPoint]
    recommendations: list[str]
    generated_at: datetime
