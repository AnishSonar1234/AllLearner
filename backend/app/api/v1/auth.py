"""First-party email/password authentication endpoints."""

from __future__ import annotations

import logging
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.api.deps import CurrentUser, DbSession
from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.db.models import User
from app.schemas.auth import (
    AuthUser,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
)
from app.schemas.common import MessageResponse
from app.services import auth_service
from app.services.email_service import send_password_reset_email

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

_GENERIC_RESET_MESSAGE = (
    "If an account exists for that email, a password reset link has been sent."
)


def _token_response(user: User, settings: Settings) -> TokenResponse:
    token = create_access_token(
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        settings=settings,
    )
    return TokenResponse(
        access_token=token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=AuthUser.model_validate(user),
    )


def _reset_url(settings: Settings, token: str) -> str:
    base = settings.frontend_url.rstrip("/")
    return f"{base}/reset-password?token={quote(token, safe='')}"


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an account and start a session",
)
async def register(
    payload: RegisterRequest,
    session: DbSession,
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    try:
        user = await auth_service.register_user(
            session,
            email=str(payload.email),
            password=payload.password,
            full_name=payload.full_name,
        )
    except auth_service.EmailAlreadyRegisteredError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with that email already exists.",
        ) from exc
    return _token_response(user, settings)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Exchange email and password for a bearer token",
)
async def login(
    payload: LoginRequest,
    session: DbSession,
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    user = await auth_service.authenticate_user(
        session, email=str(payload.email), password=payload.password
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _token_response(user, settings)


@router.get("/me", response_model=AuthUser, summary="Current authenticated account")
async def read_identity(user: CurrentUser, session: DbSession) -> AuthUser:
    account = await session.get(User, user.id)
    if account is None or not account.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return AuthUser.model_validate(account)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Acknowledge a client-side sign-out",
)
async def logout() -> Response:
    # Tokens are stateless; the client discards the bearer token. The endpoint
    # exists so clients have a stable sign-out target.
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/change-password",
    response_model=MessageResponse,
    summary="Change the signed-in account password",
)
async def change_password(
    payload: ChangePasswordRequest,
    user: CurrentUser,
    session: DbSession,
) -> MessageResponse:
    try:
        await auth_service.change_password(
            session,
            user_id=user.id,
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
    except auth_service.IncorrectCurrentPasswordError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        ) from exc
    except auth_service.InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is unavailable.",
        ) from exc
    return MessageResponse(message="Password updated.")


@router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Request a password reset link",
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    session: DbSession,
    settings: Settings = Depends(get_settings),
) -> ForgotPasswordResponse:
    user = await auth_service.find_user_by_email(session, str(payload.email))
    if user is None or not user.is_active:
        # Do not reveal whether the address is registered.
        return ForgotPasswordResponse(message=_GENERIC_RESET_MESSAGE)

    token, expires_at = auth_service.create_password_reset_token(
        settings.password_reset_expire_minutes
    )
    await auth_service.store_password_reset_token(session, user, token, expires_at)
    reset_url = _reset_url(settings, token)

    delivered = await send_password_reset_email(settings, user.email, reset_url)
    if not delivered:
        if settings.environment.lower() in {"development", "local", "test"}:
            logger.info("Password reset link for %s: %s", user.email, reset_url)
        else:
            logger.warning(
                "Password reset requested for %s but SMTP is not configured",
                user.email,
            )

    visible = settings.password_reset_token_visible and not delivered
    return ForgotPasswordResponse(
        message=_GENERIC_RESET_MESSAGE,
        reset_token=token if visible else None,
        reset_url=reset_url if visible else None,
    )


@router.post(
    "/reset-password",
    response_model=TokenResponse,
    summary="Complete a password reset and start a session",
)
async def reset_password(
    payload: ResetPasswordRequest,
    session: DbSession,
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    try:
        user = await auth_service.reset_password(
            session, token=payload.token, new_password=payload.new_password
        )
    except auth_service.InvalidPasswordResetTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This reset link is invalid or has expired.",
        ) from exc
    return _token_response(user, settings)


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Permanently delete the signed-in account and all data",
)
async def delete_account(user: CurrentUser, session: DbSession) -> Response:
    account = await session.get(User, user.id)
    if account is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found.",
        )
    await session.delete(account)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
