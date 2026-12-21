"""Resume Improvement Assistant using Groq structured JSON output with anti-fabrication rules."""

from __future__ import annotations

import logging
import re
from uuid import UUID

import httpx
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.data.skills_catalog import canonicalize_skills
from app.db.models import Job, Profile, Resume
from app.schemas.assistant import (
    ResumeImproveAction,
    ResumeImproveRequest,
    ResumeImproveResponse,
    TokenUsageOut,
)
from app.services.groq_service import GroqService, GroqServiceError
from app.services.job_providers import extract_skills_from_text
from app.services.skill_service import target_skills_for_role

logger = logging.getLogger(__name__)

IMPROVER_DISCLAIMER = (
    "Edits preserve your real facts and never fabricate experience, qualifications, or metrics. "
    "Review carefully and fill in any placeholders only with verified numbers."
)

ACTION_INSTRUCTIONS: dict[ResumeImproveAction, str] = {
    "rewrite": "Rewrite the section for clarity, conciseness, active voice, and recruiter readability while preserving every factual detail.",
    "grammar": "Correct spelling, grammar, punctuation, tense consistency, and awkward phrasing with minimal change to meaning.",
    "achievement": "Convert passive duty statements into action-oriented achievement bullets (Action + Technical Context + Outcome). Do NOT invent numbers; use '[add verified metric if available]' only where helpful.",
    "keywords": "Naturally incorporate relevant target-role/JD keywords that are already truthful and supported by the user's text or verified profile/resume skills. Put unsupported keywords into suggested_keywords only.",
    "project": "Improve project description bullets to clearly state what was built, which technologies were used, engineering approach, and verifiable testing/deployment outcome.",
}

_WEAK_PREFIXES: tuple[tuple[str, str], ...] = (
    ("responsible for ", "Delivered "),
    ("worked on ", "Developed "),
    ("helped with ", "Contributed to "),
    ("helped to ", "Supported "),
    ("tasked with ", "Executed "),
    ("was involved in ", "Collaborated on "),
    ("assisted in ", "Supported "),
    ("made ", "Built "),
)

_COMMON_TYPOS: dict[str, str] = {
    "teh": "the",
    "recieve": "receive",
    "seperate": "separate",
    "occured": "occurred",
    "managment": "management",
    "developement": "development",
    "improvment": "improvement",
    "implmented": "implemented",
    "enviroment": "environment",
    "experiance": "experience",
    "databse": "database",
    "javscript": "JavaScript",
    "phyton": "Python",
    "postgress": "PostgreSQL",
}


class GroqResumeImprovePayload(BaseModel):
    improved_text: str = Field(min_length=5, max_length=7000)
    changes_made: list[str] = Field(default_factory=list, max_length=8)
    added_keywords: list[str] = Field(default_factory=list, max_length=12)
    suggested_keywords: list[str] = Field(default_factory=list, max_length=12)
    warnings: list[str] = Field(default_factory=list, max_length=6)


SYSTEM_PROMPT = """You are a senior technical resume editor.

Absolute anti-fabrication rules:
- NEVER invent, assume, or exaggerate job titles, companies, dates, degrees, certifications, tools, user counts, revenue, percentages, latency numbers, or achievements.
- If a metric would strengthen a bullet but no metric exists in the user's input, keep it qualitative or include a bracketed placeholder like `[add verified metric]`.
- Only place a keyword into `added_keywords` if it is genuinely supported by the original text or the candidate's verified skills list.
- Put any target job keyword NOT supported by the candidate's context into `suggested_keywords` and advise learning or verifying it before adding it.
- Respond strictly with valid JSON matching this schema:
  {
    "improved_text": "string",
    "changes_made": ["string"],
    "added_keywords": ["string"],
    "suggested_keywords": ["string"],
    "warnings": ["string"]
  }"""


def _guided_improve(
    request: ResumeImproveRequest,
    *,
    verified_skills: list[str],
    target_keywords: list[str],
) -> ResumeImproveResponse:
    original = request.content.strip()
    lines = [line.strip() for line in original.splitlines() if line.strip()]
    if not lines:
        lines = [original]

    changes: list[str] = []
    warnings: list[str] = []
    improved_lines: list[str] = []
    fixed_typos = 0
    verb_upgrades = 0

    for raw_line in lines:
        bullet_prefix = "- " if raw_line.startswith(("-", "*", "•")) else ""
        body = raw_line.lstrip("-*• ").strip()

        # Normalize whitespace
        normalized = re.sub(r"\s{2,}", " ", body)

        # Fix common typos conservatively
        for bad, good in _COMMON_TYPOS.items():
            pattern = rf"\b{re.escape(bad)}\b"
            if re.search(pattern, normalized, flags=re.IGNORECASE):
                normalized = re.sub(pattern, good, normalized, flags=re.IGNORECASE)
                fixed_typos += 1

        # Upgrade weak/passive phrasing for rewrite/achievement/project modes
        if request.action in {"rewrite", "achievement", "project"}:
            lower_body = normalized.lower()
            for weak, strong in _WEAK_PREFIXES:
                if lower_body.startswith(weak):
                    normalized = strong + normalized[len(weak) :]
                    verb_upgrades += 1
                    break

        # Capitalize leading character and ensure terminal period for sentence-like bullets
        if normalized:
            normalized = normalized[0].upper() + normalized[1:]
            if len(normalized.split()) >= 4 and normalized[-1] not in ".!?:;":
                normalized += "."

        # For achievement/project mode without numbers, add a non-fabricated prompt note
        if (
            request.action in {"achievement", "project"}
            and len(normalized.split()) >= 6
            and not re.search(r"\d", normalized)
            and "[add verified" not in normalized.lower()
        ):
            normalized = normalized.rstrip(".") + " — [add verified scope or outcome if available]."

        if request.section_type in {"experience", "projects"} and not bullet_prefix:
            bullet_prefix = "- "
        improved_lines.append(f"{bullet_prefix}{normalized}")

    if fixed_typos:
        changes.append(f"Corrected {fixed_typos} common spelling or casing issue(s).")
    if verb_upgrades:
        changes.append(f"Replaced {verb_upgrades} passive opening phrase(s) with direct action verbs.")
    if request.section_type in {"experience", "projects"}:
        changes.append("Standardized bullet formatting and punctuation for ATS readability.")
    if not changes:
        changes.append("Cleaned spacing, capitalization, and sentence structure while keeping original facts intact.")

    original_lower = original.lower()
    verified_lookup = {s.lower() for s in verified_skills}
    added_keywords: list[str] = []
    suggested_keywords: list[str] = []

    for kw in target_keywords:
        low = kw.lower()
        already_in_text = bool(re.search(rf"(?<![a-z0-9]){re.escape(low)}(?![a-z0-9])", original_lower))
        if already_in_text:
            continue
        if low in verified_lookup:
            added_keywords.append(kw)
        else:
            suggested_keywords.append(kw)

    improved_text = "\n".join(improved_lines)
    if request.action == "keywords" and added_keywords:
        improved_text += f"\n\nVerified relevant keywords to weave in naturally: {', '.join(added_keywords[:6])}."
        changes.append(
            f"Highlighted {min(6, len(added_keywords))} verified skill keyword(s) supported by your profile/resume."
        )

    if suggested_keywords:
        warnings.append(
            "Target keywords not found in your verified skills were placed in suggested keywords instead of added automatically."
        )
    if request.action in {"achievement", "project"} and "[add verified" in improved_text.lower():
        warnings.append(
            "Replace bracketed placeholders only with real, verifiable numbers or outcomes; remove them if unavailable."
        )

    return ResumeImproveResponse(
        section_type=request.section_type,
        action=request.action,
        original_text=original,
        improved_text=improved_text,
        changes_made=changes,
        added_keywords=added_keywords[:8],
        suggested_keywords=suggested_keywords[:10],
        warnings=warnings,
        mode="guided",
        model=None,
        usage=None,
        disclaimer=IMPROVER_DISCLAIMER,
    )


async def improve_resume_section(
    request: ResumeImproveRequest,
    settings: Settings,
    *,
    session: AsyncSession | None = None,
    user_id: UUID | None = None,
) -> ResumeImproveResponse:
    """Improve a selected resume section with strict anti-fabrication guarantees."""
    target_role = (request.target_role or "").strip()
    job_title = ""
    job_description = (request.job_description or "").strip()
    verified_skills: list[str] = []

    if session is not None and user_id is not None:
        profile = await session.get(Profile, user_id)
        if profile is not None:
            target_role = target_role or (profile.target_role or "").strip()
            verified_skills.extend(list(profile.skills or []))

        latest_resume = (
            await session.execute(
                select(Resume)
                .where(Resume.user_id == user_id)
                .order_by(Resume.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if latest_resume is not None and isinstance(latest_resume.analysis, dict):
            skills_block = latest_resume.analysis.get("skills") or {}
            if isinstance(skills_block, dict):
                verified_skills.extend(str(s) for s in skills_block.get("detected", []))

        if request.job_id:
            try:
                job_uuid = UUID(request.job_id)
                job = await session.get(Job, job_uuid)
                if job is not None:
                    job_title = job.title
                    job_description = job_description or (
                        f"{job.description}\nRequired skills: {', '.join(job.required_skills or [])}"
                    )
            except ValueError:
                pass

    verified_skills = canonicalize_skills(verified_skills)
    if job_description or job_title:
        target_keywords = extract_skills_from_text(f"{job_title}\n{job_description}")
    elif target_role:
        target_keywords = target_skills_for_role(target_role)
    else:
        target_keywords = []

    if settings.groq_api_key:
        groq = GroqService(settings, client_factory=httpx.AsyncClient)
        user_prompt_parts = [
            f"Section type: {request.section_type}",
            f"Requested action: {request.action} — {ACTION_INSTRUCTIONS[request.action]}",
            f"Target role: {target_role or 'Not specified'}",
            f"Candidate verified skills: {', '.join(verified_skills) or 'None listed'}",
        ]
        if job_title or job_description:
            user_prompt_parts.append(f"Target job: {job_title or 'Custom JD'}")
            user_prompt_parts.append(f"Job description:\n{job_description[:2000]}")
        if target_keywords:
            user_prompt_parts.append(f"Extracted target keywords: {', '.join(target_keywords[:16])}")
        user_prompt_parts.append(f"Original section text:\n{request.content.strip()}")

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "\n\n".join(user_prompt_parts)},
        ]
        try:
            result = await groq.structured_completion_with_usage(
                messages,
                GroqResumeImprovePayload,
                model=request.model,
                temperature=0.2,
                max_tokens=1000,
                timeout=30.0,
            )
            payload = result.data
            usage_out = (
                TokenUsageOut(**result.usage.to_dict()) if result.usage is not None else None
            )
            return ResumeImproveResponse(
                section_type=request.section_type,
                action=request.action,
                original_text=request.content.strip(),
                improved_text=payload.improved_text.strip(),
                changes_made=payload.changes_made,
                added_keywords=payload.added_keywords,
                suggested_keywords=payload.suggested_keywords,
                warnings=payload.warnings,
                mode="ai",
                model=result.model,
                usage=usage_out,
                disclaimer=IMPROVER_DISCLAIMER,
            )
        except (GroqServiceError, Exception):  # noqa: BLE001
            logger.exception("Groq resume improvement failed; falling back to guided mode")

    return _guided_improve(
        request,
        verified_skills=verified_skills,
        target_keywords=target_keywords,
    )
