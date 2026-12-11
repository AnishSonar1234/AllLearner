"""Progress analytics endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.analytics import DashboardSummary
from app.services.analytics_service import build_dashboard_summary
from app.services.profile_service import get_or_create_profile

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary", response_model=DashboardSummary, summary="Dashboard progress summary")
async def summary(user: CurrentUser, session: DbSession) -> DashboardSummary:
    profile = await get_or_create_profile(session, user)
    await session.commit()
    return await build_dashboard_summary(session, profile)
