"""Versioned API router."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    analytics,
    applications,
    assistant,
    auth,
    calendar,
    health,
    jobs,
    notifications,
    planner,
    profiles,
    resumes,
    roadmaps,
    skills,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(profiles.router)
api_router.include_router(resumes.router)
api_router.include_router(jobs.router)
api_router.include_router(applications.router)
api_router.include_router(skills.router)
api_router.include_router(planner.router)
api_router.include_router(assistant.router)
api_router.include_router(roadmaps.router)
api_router.include_router(calendar.router)
api_router.include_router(notifications.router)
api_router.include_router(analytics.router)
