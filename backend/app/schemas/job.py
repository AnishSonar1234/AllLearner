"""Job finder, AI matching, saved jobs, and application tracker schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

WorkMode = Literal["remote", "hybrid", "onsite"]
ExperienceLevel = Literal["entry", "mid", "senior"]
ApplicationStatus = Literal["saved", "applied", "interviewing", "selected", "rejected"]
SortField = Literal["match", "recent", "salary", "company"]
SortOrder = Literal["asc", "desc"]


class ScoreBreakdown(BaseModel):
    skill_score: int = Field(ge=0, le=100, default=0)
    semantic_score: int = Field(ge=0, le=100, default=0)
    experience_score: int = Field(ge=0, le=100, default=0)
    education_score: int = Field(ge=0, le=100, default=0)


class AIJobAnalysis(BaseModel):
    strengths: list[str] = Field(default_factory=list)
    gaps_to_address: list[str] = Field(default_factory=list)
    tailoring_tips: list[str] = Field(default_factory=list)
    interview_focus: list[str] = Field(default_factory=list)
    mode: str = "hybrid_deterministic"
    model: str | None = None


class JobMatch(BaseModel):
    id: str
    external_id: str | None = None
    source: str = "curated"
    title: str
    company: str
    company_details: dict[str, Any] = Field(default_factory=dict)
    location: str
    work_mode: WorkMode = "remote"
    remote: bool
    level: ExperienceLevel
    min_experience_years: int | None = None
    max_experience_years: int | None = None
    experience_requirements: str = ""
    education_requirement: str = ""
    employment_type: str
    salary_range: str
    salary_min: int | None = None
    salary_max: int | None = None
    salary_currency: str = "USD"
    category: str
    description: str
    responsibilities: list[str] = Field(default_factory=list)
    required_skills: list[str]
    preferred_skills: list[str]
    posted_days_ago: int
    posted_at: datetime | None = None
    match_score: int = Field(ge=0, le=100)
    match_label: str
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    experience_compatibility: str = ""
    education_compatibility: str = ""
    recommendation_explanation: str = ""
    score_breakdown: ScoreBreakdown = Field(default_factory=ScoreBreakdown)
    ai_analysis: AIJobAnalysis = Field(default_factory=AIJobAnalysis)
    ai_enhanced: bool = False
    apply_url: str | None = None
    is_saved: bool = False
    application_status: ApplicationStatus | None = None
    application_id: str | None = None


class JobRecommendationResponse(BaseModel):
    jobs: list[JobMatch]
    total: int
    page: int = 1
    page_size: int = 20
    total_pages: int = 1
    profile_skills: list[str]
    generated_at: datetime
    disclaimer: str
    source: str = "curated"
    available_sources: list[str] = Field(default_factory=lambda: ["curated", "live"])


class JobSyncRequest(BaseModel):
    sources: list[str] | None = None
    query: str | None = Field(default=None, max_length=120)
    limit_per_provider: int = Field(default=25, ge=1, le=50)


class JobSyncResponse(BaseModel):
    inserted: int
    updated: int
    skipped_duplicates: int
    total_fetched: int
    providers: dict[str, str]


class SaveJobRequest(BaseModel):
    notes: str = Field(default="", max_length=2000)


class SavedJobOut(BaseModel):
    id: UUID
    job_id: UUID
    notes: str
    saved_at: datetime
    job: JobMatch


class SavedJobListResponse(BaseModel):
    items: list[SavedJobOut]
    total: int


class ApplicationCreateRequest(BaseModel):
    job_id: str = Field(min_length=1, max_length=180)
    status: ApplicationStatus = "applied"
    notes: str = Field(default="", max_length=4000)
    applied_at: datetime | None = None
    interview_date: datetime | None = None


class ApplicationUpdateRequest(BaseModel):
    status: ApplicationStatus | None = None
    notes: str | None = Field(default=None, max_length=4000)
    applied_at: datetime | None = None
    interview_date: datetime | None = None
    clear_interview_date: bool = False


class ApplicationOut(BaseModel):
    id: UUID
    job_id: UUID
    status: ApplicationStatus
    notes: str
    applied_at: datetime | None = None
    interview_date: datetime | None = None
    created_at: datetime
    updated_at: datetime
    job: JobMatch


class ApplicationListResponse(BaseModel):
    items: list[ApplicationOut]
    total: int
    summary: dict[str, int] = Field(default_factory=dict)


class JobMatchAnalyzeRequest(BaseModel):
    refresh_ai: bool = True
