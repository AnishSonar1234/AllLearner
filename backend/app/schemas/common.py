"""Shared API schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class MessageResponse(BaseModel):
    message: str


class HealthComponent(BaseModel):
    status: str
    message: str
    configured: bool = True


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    timestamp: datetime
    components: dict[str, HealthComponent]


class LivenessResponse(BaseModel):
    status: str = "ok"
    timestamp: datetime
