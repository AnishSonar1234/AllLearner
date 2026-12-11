"""Shared FastAPI dependencies and type aliases."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import AuthenticatedUser, get_current_user
from app.db.session import get_optional_session, get_session

CurrentUser = Annotated[AuthenticatedUser, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_session)]
OptionalDbSession = Annotated[AsyncSession | None, Depends(get_optional_session)]
