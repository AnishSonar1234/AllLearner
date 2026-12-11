"""Authentication identity endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.deps import CurrentUser

router = APIRouter(prefix="/auth", tags=["auth"])


class AuthIdentity(BaseModel):
    id: UUID
    email: str
    role: str
    full_name: str | None = None


@router.get("/me", response_model=AuthIdentity, summary="Current Supabase identity")
async def read_identity(user: CurrentUser) -> AuthIdentity:
    return AuthIdentity(
        id=user.id,
        email=user.email,
        role=user.role,
        full_name=user.full_name,
    )
