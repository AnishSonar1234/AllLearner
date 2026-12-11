"""Skill catalogue and skill-gap schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class LearningResource(BaseModel):
    title: str
    url: str
    type: str = "course"


class RoleSummary(BaseModel):
    slug: str
    name: str
    description: str
    core_skills: list[str]
    advanced_skills: list[str]
    tools: list[str]


class SkillGapItem(BaseModel):
    skill: str
    importance: str
    priority: str
    resources: list[LearningResource] = Field(default_factory=list)


class SkillGapResponse(BaseModel):
    role: RoleSummary
    readiness_score: int = Field(ge=0, le=100)
    matched_skills: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    gaps: list[SkillGapItem] = Field(default_factory=list)
    recommended_focus: list[str] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)


class RoleListResponse(BaseModel):
    roles: list[RoleSummary]
    total: int
