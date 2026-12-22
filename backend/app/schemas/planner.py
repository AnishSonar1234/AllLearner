"""Pydantic schemas for Week 5 AI Skill Gap Analyzer and Learning Planner."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

ProficiencyLevel = Literal["strong", "intermediate", "beginner", "missing"]
SkillSource = Literal[
    "user_confirmed",
    "assessment",
    "roadmap_completed",
    "profile_unverified",
    "resume_unverified",
    "missing",
]
ResourceType = Literal["docs", "course", "youtube", "tutorial", "project"]
DifficultyLevel = Literal["beginner", "intermediate", "advanced"]
PriorityLevel = Literal["high", "medium", "low"]
TopicStatus = Literal["not_started", "in_progress", "completed"]
RoadmapStatus = Literal["active", "completed", "archived"]


class CourseOut(BaseModel):
    id: UUID
    skill: str
    title: str
    provider: str
    resource_type: ResourceType
    url: str
    difficulty: DifficultyLevel
    estimated_hours: int
    is_free: bool = True
    verified: bool = True
    description: str = ""
    tags: list[str] = Field(default_factory=list)


class CourseListResponse(BaseModel):
    items: list[CourseOut]
    total: int


class SkillAssessmentItemInput(BaseModel):
    skill: str = Field(min_length=1, max_length=100)
    proficiency: ProficiencyLevel
    evidence_notes: str = Field(default="", max_length=1000)


class SkillAssessmentBatchRequest(BaseModel):
    assessments: list[SkillAssessmentItemInput] = Field(min_length=1, max_length=100)


class SkillAssessmentOut(BaseModel):
    id: UUID
    skill: str
    proficiency: ProficiencyLevel
    confidence_score: int = Field(ge=0, le=100)
    source: str
    evidence_notes: str = ""
    user_confirmed: bool
    last_assessed_at: datetime


class SkillAssessmentListResponse(BaseModel):
    items: list[SkillAssessmentOut]
    total: int


class ClassifiedSkillItem(BaseModel):
    skill: str
    importance: Literal["core", "advanced", "tool"]
    required_proficiency: ProficiencyLevel
    current_proficiency: ProficiencyLevel
    proficiency_source: SkillSource
    user_confirmed: bool
    needs_confirmation: bool
    resume_mentioned: bool = False
    gap_score: int = Field(ge=0, le=100)
    priority: PriorityLevel
    confidence_score: int = Field(ge=0, le=100)
    evidence_notes: str = ""
    courses: list[CourseOut] = Field(default_factory=list)


class SkillClassificationCounts(BaseModel):
    strong: int = 0
    intermediate: int = 0
    beginner: int = 0
    missing: int = 0
    total: int = 0
    unconfirmed: int = 0


class AIProjectSuggestion(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(min_length=1, max_length=600)
    skills_practiced: list[str] = Field(default_factory=list, max_length=8)
    difficulty: DifficultyLevel = "intermediate"
    estimated_hours: int = Field(default=10, ge=2, le=100)


class AISkillAnalysis(BaseModel):
    missing_technical_skills: list[str] = Field(default_factory=list)
    weak_areas: list[str] = Field(default_factory=list)
    readiness_summary: str = ""
    priority_skills: list[str] = Field(default_factory=list)
    recommended_projects: list[AIProjectSuggestion] = Field(default_factory=list)
    contextual_recommendations: list[str] = Field(default_factory=list)
    mode: Literal["ai", "deterministic"] = "deterministic"
    model: str | None = None


class SkillAnalysisResponse(BaseModel):
    target_role: str
    target_job_id: UUID | None = None
    target_job_title: str | None = None
    readiness_score: int = Field(ge=0, le=100)
    counts: SkillClassificationCounts
    skills: list[ClassifiedSkillItem] = Field(default_factory=list)
    ai_analysis: AISkillAnalysis
    unverified_notice: str = ""
    disclaimer: str = ""
    analyzed_at: datetime


class DailyTaskItem(BaseModel):
    id: str
    day: str
    title: str
    skill: str = ""
    duration_minutes: int = Field(default=60, ge=10, le=480)
    kind: Literal["learn", "practice", "project", "review"] = "learn"
    completed: bool = False
    hours_spent: float = 0.0
    notes: str = ""


class RoadmapModuleOut(BaseModel):
    id: UUID
    roadmap_id: UUID
    week_number: int
    order_index: int
    title: str
    weekly_goal: str
    focus_skills: list[str] = Field(default_factory=list)
    priority: PriorityLevel
    estimated_hours: int
    daily_tasks: list[DailyTaskItem] = Field(default_factory=list)
    practical_exercises: list[str] = Field(default_factory=list)
    project_milestone: str = ""
    courses: list[CourseOut] = Field(default_factory=list)
    status: TopicStatus
    progress_pct: int = Field(ge=0, le=100)
    completed_tasks: int = 0
    total_tasks: int = 0


class LearningRoadmapOut(BaseModel):
    id: UUID
    target_role: str
    target_job_id: UUID | None = None
    title: str
    summary: str
    hours_per_week: int
    duration_weeks: int
    career_priorities: list[str] = Field(default_factory=list)
    ai_analysis: AISkillAnalysis
    readiness_score: int = Field(ge=0, le=100)
    progress_pct: int = Field(ge=0, le=100)
    total_tasks: int = 0
    completed_tasks: int = 0
    generation_mode: Literal["ai", "deterministic"] = "deterministic"
    generation_model: str | None = None
    version: int = 1
    is_active: bool = True
    status: RoadmapStatus = "active"
    modules: list[RoadmapModuleOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class LearningRoadmapListResponse(BaseModel):
    items: list[LearningRoadmapOut]
    total: int


class LearningRoadmapGenerateRequest(BaseModel):
    target_role: str = Field(min_length=1, max_length=120)
    target_job_id: UUID | None = None
    current_skills: list[str] = Field(default_factory=list, max_length=60)
    hours_per_week: int = Field(default=6, ge=1, le=40)
    duration_weeks: int = Field(default=6, ge=1, le=24)
    career_priorities: list[str] = Field(default_factory=list, max_length=8)
    include_ai: bool = True


class LearningRoadmapRegenerateRequest(BaseModel):
    hours_per_week: int | None = Field(default=None, ge=1, le=40)
    duration_weeks: int | None = Field(default=None, ge=1, le=24)
    career_priorities: list[str] | None = Field(default=None, max_length=8)
    include_ai: bool = True


class TopicProgressUpdateRequest(BaseModel):
    status: TopicStatus | None = None
    completed: bool | None = None
    hours_spent: float | None = Field(default=None, ge=0.0, le=100.0)
    notes: str | None = Field(default=None, max_length=1000)
    include_ai_recommendations: bool = True


class DynamicTopicUpdateResponse(BaseModel):
    roadmap: LearningRoadmapOut
    updated_module_id: UUID
    updated_topic_key: str
    updated_skill: str
    recalculated_readiness_score: int = Field(ge=0, le=100)
    remaining_gaps: list[str] = Field(default_factory=list)
    promoted_skills: list[str] = Field(default_factory=list)
    adjusted_module_priorities: dict[str, PriorityLevel] = Field(default_factory=dict)
    contextual_recommendations: list[str] = Field(default_factory=list)
    recommendation_mode: Literal["ai", "deterministic"] = "deterministic"


# ---------------------------------------------------------------------------
# Internal strict schemas for Groq JSON validation (never trusts LLM scores!)
# ---------------------------------------------------------------------------
class GroqSkillAnalysisPayload(BaseModel):
    missing_technical_skills: list[str] = Field(default_factory=list, max_length=15)
    weak_areas: list[str] = Field(default_factory=list, max_length=10)
    readiness_summary: str = Field(default="", max_length=800)
    priority_skills: list[str] = Field(default_factory=list, max_length=10)
    recommended_projects: list[AIProjectSuggestion] = Field(default_factory=list, max_length=5)
    contextual_recommendations: list[str] = Field(default_factory=list, max_length=8)


class GroqDailyTaskPayload(BaseModel):
    day: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=240)
    skill: str = Field(default="", max_length=100)
    duration_minutes: int = Field(default=60, ge=15, le=300)
    kind: Literal["learn", "practice", "project", "review"] = "learn"


class GroqModulePayload(BaseModel):
    week_number: int = Field(ge=1, le=24)
    title: str = Field(min_length=1, max_length=200)
    weekly_goal: str = Field(min_length=1, max_length=500)
    focus_skills: list[str] = Field(default_factory=list, max_length=6)
    daily_tasks: list[GroqDailyTaskPayload] = Field(default_factory=list, max_length=7)
    practical_exercises: list[str] = Field(default_factory=list, max_length=6)
    project_milestone: str = Field(default="", max_length=500)


class GroqRoadmapPayload(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(min_length=1, max_length=800)
    modules: list[GroqModulePayload] = Field(min_length=1, max_length=24)


class GroqContextualTipPayload(BaseModel):
    contextual_recommendations: list[str] = Field(min_length=1, max_length=6)
