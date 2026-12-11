"""Job recommendation schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class JobMatch(BaseModel):
    id: str
    title: str
    company: str
    location: str
    remote: bool
    level: str
    employment_type: str
    salary_range: str
    category: str
    description: str
    required_skills: list[str]
    preferred_skills: list[str]
    posted_days_ago: int
    match_score: int = Field(ge=0, le=100)
    match_label: str
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)


class JobRecommendationResponse(BaseModel):
    jobs: list[JobMatch]
    total: int
    profile_skills: list[str]
    generated_at: datetime
    disclaimer: str
