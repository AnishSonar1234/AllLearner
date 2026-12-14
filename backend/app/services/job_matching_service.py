"""Hybrid AI job matching engine (rule-based + semantic + Groq contextual analysis)."""

from __future__ import annotations

import hashlib
import logging
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.data.skills_catalog import canonicalize_skills
from app.db.models import Job, JobMatchResult, Profile, Resume
from app.services.groq_service import GroqService, GroqServiceError

logger = logging.getLogger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+#.\-]{1,}")
_YEARS_EXP_RE = re.compile(r"(\d{1,2})\s*\+?\s*years?\s*(?:of\s+)?(?:experience|exp|in\b)?", re.IGNORECASE)
_YEAR_RANGE_RE = re.compile(r"\b(20\d{2}|199\d)\s*(?:-|to|–)\s*(20\d{2}|present|current|now)\b", re.IGNORECASE)

_STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "have", "has", "was", "were",
    "are", "you", "your", "our", "their", "will", "can", "not", "but", "into", "using",
    "about", "over", "under", "more", "than", "also", "been", "able", "across", "role",
    "team", "work", "working", "experience", "skills", "company", "build", "building",
}

EducationRank = Literal["none", "bootcamp", "associate", "bachelor", "master", "phd"]
_EDU_ORDER: dict[str, int] = {
    "none": 0,
    "bootcamp": 1,
    "associate": 2,
    "bachelor": 3,
    "master": 4,
    "phd": 5,
}


class GroqJobAnalysisPayload(BaseModel):
    """Validated JSON schema expected from Groq for contextual job analysis."""

    recommendation_explanation: str = Field(min_length=20, max_length=900)
    strengths: list[str] = Field(default_factory=list, max_length=6)
    gaps_to_address: list[str] = Field(default_factory=list, max_length=6)
    tailoring_tips: list[str] = Field(default_factory=list, max_length=6)
    interview_focus: list[str] = Field(default_factory=list, max_length=5)


@dataclass(slots=True)
class CandidateContext:
    user_id: UUID | None = None
    skills: list[str] = field(default_factory=list)
    target_role: str = ""
    headline: str = ""
    location: str = ""
    bio: str = ""
    resume_id: UUID | None = None
    resume_text: str = ""
    experience_years: float | None = None
    experience_level: Literal["entry", "mid", "senior"] = "entry"
    education_level: EducationRank = "none"
    education_summary: str = "Not specified"
    fingerprint: str = ""


def _extract_experience_years(text: str, headline: str = "") -> float | None:
    combined = f"{headline}\n{text}"
    explicit = [int(m.group(1)) for m in _YEARS_EXP_RE.finditer(combined) if 0 <= int(m.group(1)) <= 35]
    if explicit:
        return float(max(explicit))

    current_year = datetime.now(UTC).year
    spans: list[int] = []
    for match in _YEAR_RANGE_RE.finditer(combined):
        start_yr = int(match.group(1))
        raw_end = match.group(2).lower()
        end_yr = current_year if raw_end in {"present", "current", "now"} else int(raw_end)
        if 1990 <= start_yr <= end_yr <= current_year + 1:
            spans.append(max(1, end_yr - start_yr))
    if spans:
        return float(min(30, sum(spans)))

    lower = combined.lower()
    if any(word in lower for word in ("senior", "staff", "principal", "lead engineer")):
        return 5.0
    if any(word in lower for word in ("intern", "student", "fresh graduate", "entry level", "junior")):
        return 0.5
    return None


def _extract_education(text: str) -> tuple[EducationRank, str]:
    lower = text.lower()
    if any(term in lower for term in ("ph.d", "phd", "doctorate")):
        return "phd", "Doctorate / PhD"
    if any(term in lower for term in ("master", "m.s.", "msc", "m.tech", "mba")):
        return "master", "Master's degree"
    if any(term in lower for term in ("bachelor", "b.s.", "b.sc", "b.tech", "b.e.", "undergraduate", "university", "college degree")):
        return "bachelor", "Bachelor's degree"
    if any(term in lower for term in ("associate degree", "diploma")):
        return "associate", "Associate degree / Diploma"
    if "bootcamp" in lower or "certificate" in lower:
        return "bootcamp", "Bootcamp / Professional certificate"
    return "none", "Not specified"


def _infer_candidate_level(years: float | None, target_role: str, headline: str) -> Literal["entry", "mid", "senior"]:
    combined = f"{target_role} {headline}".lower()
    if years is not None:
        if years >= 5:
            return "senior"
        if years >= 2:
            return "mid"
        return "entry"
    if any(word in combined for word in ("senior", "staff", "principal", "lead")):
        return "senior"
    if any(word in combined for word in ("junior", "entry", "intern", "associate", "graduate")):
        return "entry"
    return "entry"


async def build_candidate_context(
    session: AsyncSession | None,
    *,
    user_id: UUID | None = None,
    override_skills: list[str] | None = None,
) -> CandidateContext:
    profile: Profile | None = None
    latest_resume: Resume | None = None

    if session is not None and user_id is not None:
        profile = await session.get(Profile, user_id)
        latest_resume = (
            await session.execute(
                select(Resume)
                .where(Resume.user_id == user_id)
                .order_by(Resume.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

    profile_skills = list(profile.skills or []) if profile else []
    resume_skills: list[str] = []
    if latest_resume and isinstance(latest_resume.analysis, dict):
        skills_block = latest_resume.analysis.get("skills") or {}
        if isinstance(skills_block, dict):
            resume_skills = [str(s) for s in (skills_block.get("detected") or [])]

    if override_skills is not None:
        merged_skills = canonicalize_skills(override_skills)
    else:
        merged_skills = canonicalize_skills([*profile_skills, *resume_skills])

    target_role = (profile.target_role if profile else "") or ""
    headline = (profile.headline if profile else "") or ""
    location = (profile.location if profile else "") or ""
    bio = (profile.bio if profile else "") or ""
    resume_text = (latest_resume.extracted_text if latest_resume else "") or ""
    combined_text = "\n".join(part for part in (headline, target_role, bio, resume_text) if part)

    exp_years = _extract_experience_years(combined_text, headline)
    exp_level = _infer_candidate_level(exp_years, target_role, headline)
    edu_level, edu_summary = _extract_education(combined_text)

    fingerprint_raw = "|".join(
        [
            ",".join(sorted(s.lower() for s in merged_skills)),
            target_role.lower(),
            headline.lower(),
            str(latest_resume.id if latest_resume else ""),
            str(exp_years or ""),
            edu_level,
        ]
    )
    fingerprint = hashlib.sha256(fingerprint_raw.encode("utf-8")).hexdigest()[:32]

    return CandidateContext(
        user_id=user_id,
        skills=merged_skills,
        target_role=target_role,
        headline=headline,
        location=location,
        bio=bio,
        resume_id=latest_resume.id if latest_resume else None,
        resume_text=resume_text,
        experience_years=exp_years,
        experience_level=exp_level,
        education_level=edu_level,
        education_summary=edu_summary,
        fingerprint=fingerprint,
    )


def _tokenize_weighted(text: str) -> Counter[str]:
    tokens = [
        tok
        for tok in _TOKEN_RE.findall(text.lower())
        if len(tok) >= 2 and tok not in _STOP_WORDS
    ]
    counts: Counter[str] = Counter(tokens)
    for idx in range(len(tokens) - 1):
        bigram = f"{tokens[idx]}_{tokens[idx + 1]}"
        counts[bigram] += 1
    return counts


def _cosine_similarity(left: Counter[str], right: Counter[str]) -> float:
    if not left or not right:
        return 0.0
    common = set(left).intersection(right)
    if not common:
        return 0.0
    dot = sum(left[k] * right[k] for k in common)
    norm_left = math.sqrt(sum(v * v for v in left.values()))
    norm_right = math.sqrt(sum(v * v for v in right.values()))
    if norm_left == 0 or norm_right == 0:
        return 0.0
    return dot / (norm_left * norm_right)


def _score_experience(candidate: CandidateContext, job: dict[str, Any]) -> tuple[int, str]:
    job_level = str(job.get("experience_level") or job.get("level") or "mid")
    min_years = job.get("min_experience_years")
    years = candidate.experience_years

    if years is not None and min_years is not None:
        if years >= min_years:
            max_years = job.get("max_experience_years")
            if max_years is not None and years > max_years + 3:
                return 82, "Overqualified / senior fit"
            return 95, "Strong experience fit"
        gap = min_years - years
        if gap <= 1.5:
            return 72, "Close fit (slight stretch)"
        if gap <= 3.0:
            return 48, "Growth stretch"
        return 25, "Significant experience gap"

    order = {"entry": 0, "mid": 1, "senior": 2}
    cand_idx = order.get(candidate.experience_level, 0)
    job_idx = order.get(job_level, 1)
    diff = cand_idx - job_idx
    if diff == 0:
        return 90, "Strong experience fit"
    if diff == 1:
        return 85, "Exceeds experience baseline"
    if diff == -1:
        return 62, "Growth stretch"
    if diff >= 2:
        return 75, "Senior / overqualified"
    return 35, "Significant experience gap"


def _score_education(candidate: CandidateContext, job: dict[str, Any]) -> tuple[int, str]:
    req = str(job.get("education_requirement") or "").lower()
    cand_rank = _EDU_ORDER.get(candidate.education_level, 0)

    if not req or "equivalent" in req or "portfolio" in req:
        if cand_rank >= _EDU_ORDER["bachelor"]:
            return 95, "Meets education requirement"
        if cand_rank >= _EDU_ORDER["bootcamp"]:
            return 85, "Equivalent practical path"
        return 75, "Skills-based eligibility"

    required_rank = _EDU_ORDER["bachelor"]
    if "phd" in req or "doctorate" in req:
        required_rank = _EDU_ORDER["phd"]
    elif "master" in req:
        required_rank = _EDU_ORDER["master"]

    if cand_rank >= required_rank:
        return 95, "Strong academic match"
    if cand_rank == required_rank - 1:
        return 72, "Partial academic fit"
    if cand_rank == 0:
        return 60, "Education not listed on profile/resume"
    return 50, "Below stated degree preference"


def _label(score: int) -> str:
    if score >= 75:
        return "Strong match"
    if score >= 50:
        return "Good match"
    if score >= 25:
        return "Stretch role"
    return "Explore"


def _deterministic_explanation(
    candidate: CandidateContext,
    job: dict[str, Any],
    *,
    match_score: int,
    matched_skills: list[str],
    missing_skills: list[str],
    exp_compat: str,
    edu_compat: str,
) -> dict[str, Any]:
    title = job.get("title", "this role")
    company = job.get("company", "the company")
    if matched_skills:
        matched_str = ", ".join(matched_skills[:4])
        lead = f"You match {match_score}% of {title} at {company}, anchored by {matched_str}."
    else:
        lead = f"You have a {match_score}% compatibility baseline for {title} at {company}."

    if missing_skills:
        gap_str = ", ".join(missing_skills[:3])
        gap_line = f" Key gaps to close include {gap_str}."
    else:
        gap_line = " You cover the listed technical skill requirements."

    exp_line = f" Experience assessment: {exp_compat}."

    strengths = [
        f"Matched skill: {skill}" for skill in matched_skills[:3]
    ] or ["Transferable domain context from your profile."]
    if exp_compat.startswith("Strong") or exp_compat.startswith("Exceeds"):
        strengths.append(f"Experience aligns well ({exp_compat}).")

    gaps = [f"Build hands-on proof with {skill}" for skill in missing_skills[:4]]
    tips = [
        f"Mirror keywords like {', '.join((job.get('required_skills') or [])[:3])} in your resume summary."
        if job.get("required_skills")
        else f"Highlight projects relevant to {title}.",
        "Quantify outcomes in recent projects matching the listed responsibilities.",
    ]
    if missing_skills:
        tips.append(f"Add a small portfolio project or study note covering {missing_skills[0]}.")

    interview_focus = [
        f"Walk through a project using {matched_skills[0]}."
        if matched_skills
        else f"Explain your foundation for {title}.",
        f"Prepare for questions on {(job.get('responsibilities') or [title])[0][:90]}",
    ]
    return {
        "recommendation_explanation": f"{lead}{gap_line}{exp_line}",
        "strengths": strengths[:4],
        "gaps_to_address": gaps[:4],
        "tailoring_tips": tips[:4],
        "interview_focus": interview_focus[:3],
        "education_compatibility": edu_compat,
    }


def score_job_hybrid(candidate: CandidateContext, job: dict[str, Any]) -> dict[str, Any]:
    """Compute transparent deterministic hybrid compatibility score and breakdown."""
    skill_lookup = {skill.lower() for skill in candidate.skills}
    required = list(job.get("required_skills") or [])
    preferred = list(job.get("preferred_skills") or [])

    matched_required = [s for s in required if s.lower() in skill_lookup]
    matched_preferred = [s for s in preferred if s.lower() in skill_lookup]
    matched_skills = matched_required + matched_preferred
    missing_skills = [s for s in required + preferred if s.lower() not in skill_lookup]

    if required:
        req_ratio = len(matched_required) / len(required)
    else:
        req_ratio = 0.5 if candidate.skills else 0.0
    if preferred:
        pref_ratio = len(matched_preferred) / len(preferred)
    else:
        pref_ratio = 0.5 if candidate.skills else 0.0

    skill_score = round(req_ratio * 78 + pref_ratio * 22)
    if matched_required:
        skill_score = min(100, skill_score + 4)
    if not candidate.skills:
        skill_score = 0

    candidate_doc = " ".join(
        [
            candidate.target_role,
            candidate.headline,
            candidate.bio,
            " ".join(candidate.skills),
            candidate.resume_text[:4000],
        ]
    )
    job_doc = " ".join(
        [
            str(job.get("title") or ""),
            str(job.get("category") or ""),
            str(job.get("description") or ""),
            " ".join(job.get("responsibilities") or []),
            " ".join(required),
            " ".join(preferred),
        ]
    )
    raw_sim = _cosine_similarity(_tokenize_weighted(candidate_doc), _tokenize_weighted(job_doc))
    semantic_score = min(100, round(raw_sim * 180))

    experience_score, exp_compat = _score_experience(candidate, job)
    education_score, edu_compat = _score_education(candidate, job)

    if not candidate.skills and not candidate.resume_text and not candidate.target_role:
        match_score = round(experience_score * 0.15 + education_score * 0.10)
    else:
        match_score = round(
            skill_score * 0.55
            + semantic_score * 0.20
            + experience_score * 0.15
            + education_score * 0.10
        )
    match_score = max(0, min(100, match_score))

    deterministic = _deterministic_explanation(
        candidate,
        job,
        match_score=match_score,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        exp_compat=exp_compat,
        edu_compat=edu_compat,
    )

    return {
        "match_score": match_score,
        "match_label": _label(match_score),
        "skill_score": max(0, min(100, skill_score)),
        "semantic_score": max(0, min(100, semantic_score)),
        "experience_score": max(0, min(100, experience_score)),
        "education_score": max(0, min(100, education_score)),
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "experience_compatibility": exp_compat,
        "education_compatibility": edu_compat,
        "recommendation_explanation": deterministic["recommendation_explanation"],
        "ai_analysis": {
            "strengths": deterministic["strengths"],
            "gaps_to_address": deterministic["gaps_to_address"],
            "tailoring_tips": deterministic["tailoring_tips"],
            "interview_focus": deterministic["interview_focus"],
            "mode": "hybrid_deterministic",
        },
        "ai_enhanced": False,
    }


async def generate_groq_match_analysis(
    candidate: CandidateContext,
    job: dict[str, Any],
    hybrid: dict[str, Any],
    settings: Settings,
    *,
    client_factory: Any | None = None,
) -> dict[str, Any]:
    """Use Groq for contextual explanation & career advice without altering numerical scores."""
    groq = GroqService(settings, client_factory=client_factory)
    if not groq.configured:
        return hybrid

    system_prompt = (
        "You are an AI Job Matching Advisor. You must return valid JSON matching this schema:\n"
        '{"recommendation_explanation": str, "strengths": [str], "gaps_to_address": [str], '
        '"tailoring_tips": [str], "interview_focus": [str]}.\n'
        "Rules:\n"
        "- Do NOT recalculate or contradict the provided numerical compatibility score.\n"
        "- Ground your explanation strictly in the candidate's actual skills, experience, education, "
        "and the job's requirements and responsibilities.\n"
        "- Keep recommendation_explanation to 2-3 clear sentences."
    )
    user_payload = {
        "candidate": {
            "target_role": candidate.target_role,
            "headline": candidate.headline,
            "skills": candidate.skills[:20],
            "experience_years": candidate.experience_years,
            "experience_level": candidate.experience_level,
            "education": candidate.education_summary,
            "resume_excerpt": candidate.resume_text[:1200],
        },
        "job": {
            "title": job.get("title"),
            "company": job.get("company"),
            "location": job.get("location"),
            "work_mode": job.get("work_mode"),
            "experience_requirements": job.get("experience_requirements"),
            "education_requirement": job.get("education_requirement"),
            "required_skills": job.get("required_skills"),
            "preferred_skills": job.get("preferred_skills"),
            "responsibilities": (job.get("responsibilities") or [])[:4],
            "description": str(job.get("description") or "")[:900],
        },
        "computed_hybrid_scores": {
            "match_score": hybrid["match_score"],
            "skill_score": hybrid["skill_score"],
            "semantic_score": hybrid["semantic_score"],
            "experience_compatibility": hybrid["experience_compatibility"],
            "education_compatibility": hybrid["education_compatibility"],
            "matched_skills": hybrid["matched_skills"],
            "missing_skills": hybrid["missing_skills"],
        },
    }

    try:
        parsed = await groq.structured_completion(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Analyze this candidate-job fit:\n{user_payload}"},
            ],
            GroqJobAnalysisPayload,
            temperature=0.25,
            max_tokens=700,
        )
        return {
            **hybrid,
            "recommendation_explanation": parsed.recommendation_explanation,
            "ai_analysis": {
                "strengths": parsed.strengths,
                "gaps_to_address": parsed.gaps_to_address,
                "tailoring_tips": parsed.tailoring_tips,
                "interview_focus": parsed.interview_focus,
                "mode": "groq_ai",
                "model": settings.groq_model,
            },
            "ai_enhanced": True,
        }
    except GroqServiceError as exc:
        logger.warning("Groq contextual job analysis unavailable (%s); keeping deterministic explanation", exc)
        return hybrid


async def persist_match_result(
    session: AsyncSession,
    *,
    user_id: UUID,
    job_id: UUID,
    candidate: CandidateContext,
    result: dict[str, Any],
) -> JobMatchResult:
    existing = (
        await session.execute(
            select(JobMatchResult).where(
                JobMatchResult.user_id == user_id,
                JobMatchResult.job_id == job_id,
            )
        )
    ).scalar_one_or_none()

    if existing is None:
        row = JobMatchResult(
            user_id=user_id,
            job_id=job_id,
            resume_id=candidate.resume_id,
            match_score=result["match_score"],
            skill_score=result["skill_score"],
            semantic_score=result["semantic_score"],
            experience_score=result["experience_score"],
            education_score=result["education_score"],
            matched_skills=result["matched_skills"],
            missing_skills=result["missing_skills"],
            experience_compatibility=result["experience_compatibility"],
            education_compatibility=result["education_compatibility"],
            recommendation_explanation=result["recommendation_explanation"],
            ai_analysis=result["ai_analysis"],
            ai_enhanced=bool(result.get("ai_enhanced", False)),
            profile_fingerprint=candidate.fingerprint,
        )
        session.add(row)
        await session.commit()
        await session.refresh(row)
        return row

    existing.resume_id = candidate.resume_id
    existing.match_score = result["match_score"]
    existing.skill_score = result["skill_score"]
    existing.semantic_score = result["semantic_score"]
    existing.experience_score = result["experience_score"]
    existing.education_score = result["education_score"]
    existing.matched_skills = result["matched_skills"]
    existing.missing_skills = result["missing_skills"]
    existing.experience_compatibility = result["experience_compatibility"]
    existing.education_compatibility = result["education_compatibility"]
    existing.recommendation_explanation = result["recommendation_explanation"]
    existing.ai_analysis = result["ai_analysis"]
    existing.ai_enhanced = bool(result.get("ai_enhanced", False))
    existing.profile_fingerprint = candidate.fingerprint
    await session.commit()
    await session.refresh(existing)
    return existing


def job_row_to_dict(job: Job) -> dict[str, Any]:
    posted_at = job.posted_at
    if posted_at.tzinfo is None:
        posted_at = posted_at.replace(tzinfo=UTC)
    days_ago = max(0, (datetime.now(UTC) - posted_at).days)
    return {
        "id": str(job.id),
        "db_id": job.id,
        "external_id": job.external_id,
        "source": job.source,
        "title": job.title,
        "company": job.company,
        "company_details": job.company_details or {"name": job.company},
        "location": job.location,
        "work_mode": job.work_mode,
        "remote": job.remote,
        "level": job.experience_level,
        "experience_level": job.experience_level,
        "min_experience_years": job.min_experience_years,
        "max_experience_years": job.max_experience_years,
        "experience_requirements": job.experience_requirements,
        "education_requirement": job.education_requirement,
        "employment_type": job.employment_type,
        "salary_range": job.salary_range,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "salary_currency": job.salary_currency,
        "category": job.category,
        "description": job.description,
        "responsibilities": list(job.responsibilities or []),
        "required_skills": list(job.required_skills or []),
        "preferred_skills": list(job.preferred_skills or []),
        "posted_days_ago": days_ago,
        "posted_at": posted_at,
        "apply_url": job.apply_url,
    }
