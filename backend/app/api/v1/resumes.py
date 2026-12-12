"""Resume upload, analysis and history endpoints."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, OptionalDbSession
from app.core.config import get_settings
from app.db.models import Profile, Resume, ResumeFile
from app.schemas.resume import (
    ResumeAnalysis,
    ResumeAnalyzeResponse,
    ResumeDetailResponse,
    ResumeHistoryItem,
    ResumeHistoryResponse,
)
from app.services.profile_service import get_or_create_profile
from app.services.resume_service import (
    ALLOWED_EXTENSIONS,
    ResumeExtractionError,
    analyze_resume,
    extract_text,
)

router = APIRouter(prefix="/resumes", tags=["resumes"])


@router.post("/analyze", response_model=ResumeAnalyzeResponse, summary="Analyze a resume")
async def analyze(
    user: CurrentUser,
    session: OptionalDbSession,
    file: UploadFile = File(...),
) -> ResumeAnalyzeResponse:
    settings = get_settings()
    filename = (file.filename or "resume").strip()
    suffix = "." + filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported file type. Upload a PDF, DOCX, TXT or Markdown resume.",
        )

    max_bytes = settings.max_resume_size_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File is too large. Maximum size is {settings.max_resume_size_mb} MB.",
        )
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="The uploaded file is empty."
        )

    try:
        text = extract_text(filename, file.content_type or "", data)
    except ResumeExtractionError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc

    profile: Profile | None = None
    if session is not None:
        profile = await get_or_create_profile(session, user)

    target_role = profile.target_role if profile and profile.target_role else None
    target_skills = list(profile.skills or []) if profile else []
    analysis = analyze_resume(
        text, target_role=target_role, target_skills=target_skills
    )
    analysis_model = ResumeAnalysis.model_validate(analysis)

    resume_id: UUID | None = None
    persisted = False
    has_file = False
    if session is not None and profile is not None:
        clean_name = filename[:255]
        clean_type = (file.content_type or "application/octet-stream")[:120]
        record = Resume(
            user_id=user.id,
            filename=clean_name,
            content_type=clean_type,
            size_bytes=len(data),
            extracted_text=text,
            ats_score=analysis["ats_score"],
            analysis=analysis,
        )
        session.add(record)
        await session.flush()
        session.add(
            ResumeFile(
                resume_id=record.id,
                filename=clean_name,
                content_type=clean_type,
                size_bytes=len(data),
                content=data,
            )
        )
        await session.commit()
        await session.refresh(record)
        resume_id = record.id
        persisted = True
        has_file = True

    return ResumeAnalyzeResponse(
        id=resume_id,
        filename=filename,
        analyzed_at=datetime.now(UTC),
        persisted=persisted,
        has_file=has_file,
        analysis=analysis_model,
    )


@router.get("/history", response_model=ResumeHistoryResponse, summary="Resume analysis history")
async def history(user: CurrentUser, session: DbSession) -> ResumeHistoryResponse:
    rows = (
        await session.execute(
            select(Resume)
            .where(Resume.user_id == user.id)
            .order_by(Resume.created_at.desc())
            .limit(20)
        )
    ).scalars().all()

    file_ids: set[UUID] = set()
    if rows:
        resume_ids = [row.id for row in rows]
        file_ids = set(
            (
                await session.execute(
                    select(ResumeFile.resume_id).where(ResumeFile.resume_id.in_(resume_ids))
                )
            )
            .scalars()
            .all()
        )

    items: list[ResumeHistoryItem] = []
    for row in rows:
        try:
            analysis = ResumeAnalysis.model_validate(row.analysis)
        except Exception:  # noqa: BLE001 - skip malformed historical rows
            continue
        items.append(
            ResumeHistoryItem(
                id=row.id,
                filename=row.filename,
                ats_score=row.ats_score,
                created_at=row.created_at,
                has_file=row.id in file_ids,
                analysis=analysis,
            )
        )
    return ResumeHistoryResponse(items=items, total=len(items))


@router.get("/{resume_id}", response_model=ResumeDetailResponse, summary="Get a resume analysis")
async def read_resume(
    resume_id: UUID, user: CurrentUser, session: DbSession
) -> ResumeDetailResponse:
    row = (
        await session.execute(
            select(Resume).where(Resume.id == resume_id, Resume.user_id == user.id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    file_exists = (
        await session.execute(
            select(ResumeFile.resume_id).where(ResumeFile.resume_id == row.id)
        )
    ).scalar_one_or_none() is not None
    return ResumeDetailResponse(
        id=row.id,
        filename=row.filename,
        ats_score=row.ats_score,
        created_at=row.created_at,
        has_file=file_exists,
        analysis=ResumeAnalysis.model_validate(row.analysis),
    )


def _safe_download_filename(filename: str) -> str:
    cleaned = re.sub(r'[^A-Za-z0-9._-]+', "_", filename.strip())
    return cleaned.strip("._") or "resume.txt"


@router.get("/{resume_id}/download", summary="Download the original uploaded resume file")
async def download_resume(
    resume_id: UUID, user: CurrentUser, session: DbSession
) -> Response:
    row = (
        await session.execute(
            select(Resume).where(Resume.id == resume_id, Resume.user_id == user.id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")

    stored = await session.get(ResumeFile, row.id)
    if stored is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Original resume file is not available for this analysis.",
        )

    safe_name = _safe_download_filename(stored.filename)
    return Response(
        content=stored.content,
        media_type=stored.content_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a resume")
async def delete_resume(resume_id: UUID, user: CurrentUser, session: DbSession) -> None:
    row = (
        await session.execute(
            select(Resume).where(Resume.id == resume_id, Resume.user_id == user.id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    await session.delete(row)
    await session.commit()
