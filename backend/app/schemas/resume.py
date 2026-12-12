"""Resume analysis schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class ResumeSection(BaseModel):
    name: str
    present: bool


class ResumeSkillGroups(BaseModel):
    detected: list[str] = Field(default_factory=list)
    matched: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)


class ResumeStats(BaseModel):
    word_count: int
    character_count: int
    estimated_pages: float
    has_email: bool
    has_phone: bool
    has_links: bool


class ResumeAnalysis(BaseModel):
    ats_score: int = Field(ge=0, le=100)
    grade: str
    summary: str
    sections: list[ResumeSection]
    skills: ResumeSkillGroups
    strengths: list[str]
    suggestions: list[str]
    stats: ResumeStats
    keywords: list[str] = Field(default_factory=list)


class ResumeAnalyzeResponse(BaseModel):
    id: UUID | None = None
    filename: str
    analyzed_at: datetime
    persisted: bool
    has_file: bool = False
    analysis: ResumeAnalysis


class ResumeHistoryItem(BaseModel):
    id: UUID
    filename: str
    ats_score: int
    created_at: datetime
    has_file: bool = False
    analysis: ResumeAnalysis


class ResumeHistoryResponse(BaseModel):
    items: list[ResumeHistoryItem]
    total: int


class ResumeDetailResponse(ResumeHistoryItem):
    pass
