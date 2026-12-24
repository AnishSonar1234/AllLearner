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


class JobsStatsSummary(BaseModel):
    recommended_count: int = 0
    saved_count: int = 0
    top_match_score: int = 0
    avg_match_score: int = 0


class ApplicationsStatsSummary(BaseModel):
    total: int = 0
    saved: int = 0
    applied: int = 0
    interviewing: int = 0
    selected: int = 0
    rejected: int = 0
    upcoming_interviews: int = 0
    interview_rate_pct: int = 0


class LearningHoursSummary(BaseModel):
    total_hours: float = 0.0
    this_week_hours: float = 0.0
    planned_this_week_hours: float = 0.0
    completed_sessions: int = 0
    missed_sessions: int = 0
    scheduled_sessions: int = 0


class SkillCompletionSummary(BaseModel):
    completion_pct: int = 0
    confirmed_skills: int = 0
    strong_skills: int = 0
    intermediate_skills: int = 0
    beginner_skills: int = 0
    missing_skills: int = 0


class WeeklyProductivityPoint(BaseModel):
    label: str
    start_date: date
    completed_tasks: int = 0
    learning_hours: float = 0.0
    productivity_score: int = 0


class CalendarStatsSummary(BaseModel):
    upcoming_count: int = 0
    missed_count: int = 0
    next_event: CalendarEventOut | None = None
    upcoming_events: list[CalendarEventOut] = Field(default_factory=list)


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
    jobs: JobsStatsSummary = Field(default_factory=JobsStatsSummary)
    applications: ApplicationsStatsSummary = Field(default_factory=ApplicationsStatsSummary)
    learning: LearningHoursSummary = Field(default_factory=LearningHoursSummary)
    skill_completion: SkillCompletionSummary = Field(default_factory=SkillCompletionSummary)
    calendar: CalendarStatsSummary
    activity: list[ActivityPoint]
    weekly_productivity: list[WeeklyProductivityPoint] = Field(default_factory=list)
    ats_trend: list[ScorePoint]
    skill_breakdown: list[SkillCategoryPoint]
    unread_notifications: int = 0
    recommendations: list[str]
    generated_at: datetime
