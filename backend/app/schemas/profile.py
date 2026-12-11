"""Profile request/response schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProfileBase(BaseModel):
    full_name: str = Field(default="", max_length=120)
    headline: str = Field(default="", max_length=160)
    target_role: str = Field(default="", max_length=120)
    location: str = Field(default="", max_length=120)
    bio: str = Field(default="", max_length=2000)
    avatar_url: str | None = Field(default=None, max_length=500)
    skills: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("skills")
    @classmethod
    def _clean_skills(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            skill = " ".join(str(item).strip().split())
            if skill and skill.lower() not in {existing.lower() for existing in cleaned}:
                cleaned.append(skill[:80])
        return cleaned

    @field_validator("avatar_url")
    @classmethod
    def _validate_avatar_url(cls, value: str | None) -> str | None:
        if not value:
            return None
        if not value.startswith(("http://", "https://")):
            raise ValueError("avatar_url must be an http(s) URL")
        return value


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    headline: str | None = Field(default=None, max_length=160)
    target_role: str | None = Field(default=None, max_length=120)
    location: str | None = Field(default=None, max_length=120)
    bio: str | None = Field(default=None, max_length=2000)
    avatar_url: str | None = Field(default=None, max_length=500)
    skills: list[str] | None = Field(default=None, max_length=50)

    @field_validator("full_name", "headline", "target_role", "location", "bio")
    @classmethod
    def _strip_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip()

    @field_validator("skills")
    @classmethod
    def _clean_skills(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned: list[str] = []
        for item in value:
            skill = " ".join(str(item).strip().split())
            if skill and skill.lower() not in {existing.lower() for existing in cleaned}:
                cleaned.append(skill[:80])
        return cleaned

    @field_validator("avatar_url")
    @classmethod
    def _validate_avatar_url(cls, value: str | None) -> str | None:
        if not value:
            return None
        if not value.startswith(("http://", "https://")):
            raise ValueError("avatar_url must be an http(s) URL")
        return value


class ProfileOut(ProfileBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    created_at: datetime
    updated_at: datetime
