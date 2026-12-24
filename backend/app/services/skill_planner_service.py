"""Week 5 AI Skill Gap Analyzer, Verified Course Planner & Dynamic Learning Roadmap service."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.data.courses_catalog import build_verified_course_seed
from app.data.skills_catalog import canonicalize_skills, normalize_skill
from app.db.models import (
    Course,
    Job,
    LearningRoadmap,
    Profile,
    Resume,
    RoadmapModule,
    SkillAssessment,
    UserProgress,
)
from app.schemas.planner import (
    AIProjectSuggestion,
    AISkillAnalysis,
    ClassifiedSkillItem,
    CourseOut,
    DailyTaskItem,
    DynamicTopicUpdateResponse,
    GroqContextualTipPayload,
    GroqRoadmapPayload,
    GroqSkillAnalysisPayload,
    LearningRoadmapGenerateRequest,
    LearningRoadmapOut,
    LearningRoadmapRegenerateRequest,
    ProficiencyLevel,
    RoadmapModuleOut,
    SkillAnalysisResponse,
    SkillAssessmentItemInput,
    SkillClassificationCounts,
    SkillSource,
    TopicProgressUpdateRequest,
)
from app.services.groq_service import GroqService, GroqServiceError
from app.services.notification_service import create_notification
from app.services.skill_service import RoleNotFoundError, find_role

logger = logging.getLogger(__name__)

PROFICIENCY_SCORE: dict[str, int] = {
    "missing": 0,
    "beginner": 30,
    "intermediate": 65,
    "strong": 100,
}

IMPORTANCE_WEIGHT: dict[str, int] = {
    "core": 3,
    "advanced": 2,
    "tool": 1,
}

REQUIRED_PROFICIENCY: dict[str, ProficiencyLevel] = {
    "core": "strong",
    "advanced": "intermediate",
    "tool": "beginner",
}

CONFIDENCE_BY_SOURCE: dict[str, dict[str, int]] = {
    "user_confirmed": {"strong": 90, "intermediate": 75, "beginner": 55, "missing": 90},
    "assessment": {"strong": 95, "intermediate": 80, "beginner": 60, "missing": 95},
    "roadmap_completed": {"strong": 85, "intermediate": 65, "beginner": 45, "missing": 0},
    "profile_unverified": {"strong": 35, "intermediate": 35, "beginner": 35, "missing": 0},
    "resume_unverified": {"strong": 25, "intermediate": 25, "beginner": 25, "missing": 0},
    "missing": {"missing": 0, "beginner": 0, "intermediate": 0, "strong": 0},
}

DISCLAIMER = (
    "Proficiency levels are never inferred as Intermediate or Strong from resume keywords alone. "
    "Confirm your self-assessment to improve readiness accuracy. Course links are served strictly "
    "from the verified catalog."
)


class PlannerNotFoundError(LookupError):
    """Raised when a roadmap, module, topic, or job does not exist for the user."""


def _canonical_name(raw: str) -> str:
    return normalize_skill(raw) or " ".join(raw.strip().split())


def _course_out(row: Course) -> CourseOut:
    return CourseOut(
        id=row.id,
        skill=row.skill,
        title=row.title,
        provider=row.provider,
        resource_type=row.resource_type,  # type: ignore[arg-type]
        url=row.url,
        difficulty=row.difficulty,  # type: ignore[arg-type]
        estimated_hours=row.estimated_hours,
        is_free=row.is_free,
        verified=row.verified,
        description=row.description,
        tags=list(row.tags or []),
    )


async def ensure_verified_courses_seeded(session: AsyncSession) -> list[Course]:
    """Idempotently seed verified learning resources into `courses` without inventing links."""
    existing = (await session.execute(select(Course))).scalars().all()
    by_url = {row.url: row for row in existing}
    seed = build_verified_course_seed()
    added = False

    for entry in seed:
        if entry["url"] in by_url:
            continue
        row = Course(
            skill=entry["skill"],
            title=entry["title"],
            provider=entry["provider"],
            resource_type=entry["resource_type"],
            url=entry["url"],
            difficulty=entry["difficulty"],
            estimated_hours=entry["estimated_hours"],
            is_free=entry["is_free"],
            verified=entry["verified"],
            description=entry["description"],
            tags=list(entry["tags"]),
        )
        session.add(row)
        by_url[entry["url"]] = row
        added = True

    if added:
        await session.commit()
        existing = (await session.execute(select(Course))).scalars().all()
    return list(existing)


async def list_courses(
    session: AsyncSession,
    *,
    skill: str | None = None,
    resource_type: str | None = None,
    difficulty: str | None = None,
    query: str | None = None,
    limit: int = 80,
) -> list[CourseOut]:
    await ensure_verified_courses_seeded(session)
    stmt = select(Course).order_by(Course.skill.asc(), Course.resource_type.asc(), Course.title.asc())
    if resource_type:
        stmt = stmt.where(Course.resource_type == resource_type)
    if difficulty:
        stmt = stmt.where(Course.difficulty == difficulty)
    rows = (await session.execute(stmt)).scalars().all()

    normalized_skill = _canonical_name(skill).lower() if skill else ""
    needle = (query or "").strip().lower()
    filtered: list[CourseOut] = []
    for row in rows:
        if normalized_skill and row.skill.lower() != normalized_skill and not any(
            t.lower() == normalized_skill for t in (row.tags or [])
        ):
            continue
        if needle:
            haystack = f"{row.skill} {row.title} {row.provider} {row.description}".lower()
            if needle not in haystack:
                continue
        filtered.append(_course_out(row))
        if len(filtered) >= limit:
            break
    return filtered


def _courses_for_skill_map(courses: list[Course]) -> dict[str, list[Course]]:
    mapping: dict[str, list[Course]] = {}
    for course in courses:
        mapping.setdefault(course.skill.lower(), []).append(course)
        for tag in course.tags or []:
            tag_low = str(tag).lower()
            if (
                tag_low not in {course.skill.lower(), "docs", "course", "youtube", "tutorial", "project", "free", "practice"}
                and course not in mapping.get(tag_low, [])
            ):
                mapping.setdefault(tag_low, []).append(course)
    return mapping


async def list_user_assessments(
    session: AsyncSession,
    user_id: UUID,
) -> list[SkillAssessment]:
    rows = (
        await session.execute(
            select(SkillAssessment)
            .where(SkillAssessment.user_id == user_id)
            .order_by(SkillAssessment.skill.asc())
        )
    ).scalars().all()
    return list(rows)


async def upsert_user_assessments(
    session: AsyncSession,
    user_id: UUID,
    items: list[SkillAssessmentItemInput],
) -> list[SkillAssessment]:
    existing_rows = await list_user_assessments(session, user_id)
    by_skill = {row.skill.lower(): row for row in existing_rows}
    now = datetime.now(UTC)

    for item in items:
        canonical = _canonical_name(item.skill)
        if not canonical:
            continue
        key = canonical.lower()
        confidence = CONFIDENCE_BY_SOURCE["user_confirmed"][item.proficiency]
        if key in by_skill:
            row = by_skill[key]
            row.proficiency = item.proficiency
            row.confidence_score = confidence
            row.source = "user_confirmed"
            row.user_confirmed = True
            row.evidence_notes = item.evidence_notes.strip()
            row.last_assessed_at = now
        else:
            row = SkillAssessment(
                user_id=user_id,
                skill=canonical,
                proficiency=item.proficiency,
                confidence_score=confidence,
                source="user_confirmed",
                evidence_notes=item.evidence_notes.strip(),
                user_confirmed=True,
                last_assessed_at=now,
            )
            session.add(row)
            by_skill[key] = row

    await session.commit()
    return await list_user_assessments(session, user_id)


def _extract_target_requirements(
    target_role: str,
    job: Job | None = None,
) -> tuple[str, list[tuple[str, str]]]:
    """Return `(resolved_role_name, [(skill, importance), ...])`."""
    if job is not None:
        seen: set[str] = set()
        reqs: list[tuple[str, str]] = []
        for s in canonicalize_skills(list(job.required_skills or [])):
            if s.lower() not in seen:
                seen.add(s.lower())
                reqs.append((s, "core"))
        for s in canonicalize_skills(list(job.preferred_skills or [])):
            if s.lower() not in seen:
                seen.add(s.lower())
                reqs.append((s, "advanced"))
        if reqs:
            return job.title, reqs

    try:
        role = find_role(target_role)
        reqs = []
        seen: set[str] = set()
        for s in role["core_skills"]:
            if s.lower() not in seen:
                seen.add(s.lower())
                reqs.append((s, "core"))
        for s in role["advanced_skills"]:
            if s.lower() not in seen:
                seen.add(s.lower())
                reqs.append((s, "advanced"))
        for s in role["tools"]:
            if s.lower() not in seen:
                seen.add(s.lower())
                reqs.append((s, "tool"))
        return role["name"], reqs
    except RoleNotFoundError:
        # Generic balanced fallback for custom role names.
        fallback_skills = [
            ("Python", "core"),
            ("SQL", "core"),
            ("Git", "core"),
            ("REST APIs", "advanced"),
            ("Testing", "advanced"),
            ("System Design", "advanced"),
            ("Docker", "tool"),
            ("CI/CD", "tool"),
        ]
        return target_role.strip() or "Target Role", fallback_skills


async def _load_resume_detected_skills(session: AsyncSession, user_id: UUID) -> set[str]:
    resume = (
        await session.execute(
            select(Resume)
            .where(Resume.user_id == user_id)
            .order_by(Resume.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if resume is None or not isinstance(resume.analysis, dict):
        return set()
    skills_block = resume.analysis.get("skills") or {}
    detected = skills_block.get("detected") if isinstance(skills_block, dict) else []
    return {s.lower() for s in canonicalize_skills([str(x) for x in (detected or [])])}


def _deterministic_priority(
    importance: str,
    current: ProficiencyLevel,
    required: ProficiencyLevel,
) -> str:
    gap = max(0, PROFICIENCY_SCORE[required] - PROFICIENCY_SCORE[current])
    if gap == 0:
        return "low"
    if importance == "core" and current in {"missing", "beginner"}:
        return "high"
    if importance == "advanced" and current == "missing":
        return "high"
    if gap >= 35:
        return "medium"
    return "low"


def _build_deterministic_ai_analysis(
    target_role: str,
    classified: list[ClassifiedSkillItem],
    readiness_score: int,
) -> AISkillAnalysis:
    missing = [s.skill for s in classified if s.current_proficiency == "missing"]
    weak = [
        s.skill
        for s in classified
        if s.current_proficiency == "beginner" and s.required_proficiency in {"intermediate", "strong"}
    ]
    unconfirmed = [s.skill for s in classified if s.needs_confirmation]
    priorities = [
        s.skill
        for s in sorted(
            [item for item in classified if item.gap_score > 0],
            key=lambda x: ({"high": 0, "medium": 1, "low": 2}[x.priority], -x.gap_score, x.skill),
        )[:5]
    ]

    projects: list[AIProjectSuggestion] = []
    if priorities:
        core_pair = priorities[:2]
        projects.append(
            AIProjectSuggestion(
                title=f"{target_role} Core Practice Build",
                description=(
                    f"Build a small end-to-end mini-project focused on {', '.join(core_pair)} "
                    "with automated tests and a concise README explaining trade-offs."
                ),
                skills_practiced=core_pair,
                difficulty="beginner" if readiness_score < 45 else "intermediate",
                estimated_hours=8,
            )
        )
    if len(priorities) >= 3:
        stretch = priorities[1:4]
        projects.append(
            AIProjectSuggestion(
                title=f"Portfolio Capstone: {priorities[0]} + {stretch[-1]}",
                description=(
                    f"Combine {', '.join(stretch)} into a deployable portfolio piece aligned with "
                    f"{target_role} job expectations."
                ),
                skills_practiced=stretch,
                difficulty="intermediate",
                estimated_hours=14,
            )
        )

    tips: list[str] = []
    if unconfirmed:
        tips.append(
            f"Confirm your actual proficiency for {', '.join(unconfirmed[:4])} — resume or profile keywords alone are not counted as Intermediate or Strong."
        )
    if priorities:
        tips.append(
            f"Focus first on {priorities[0]} to close the largest weighted gap for {target_role}."
        )
    if weak:
        tips.append(
            f"Strengthen weak fundamentals in {', '.join(weak[:3])} with practical exercises before advanced topics."
        )
    if not tips:
        tips.append(
            f"Your confirmed skills align strongly with {target_role}. Focus on depth, code reviews, and portfolio storytelling."
        )

    if readiness_score >= 75:
        summary = f"Strong readiness for {target_role}. Prioritize depth, real-world projects, and interview storytelling."
    elif readiness_score >= 45:
        summary = f"Developing readiness for {target_role}. Closing {len(missing)} missing and {len(weak)} beginner core areas will raise job fit quickly."
    else:
        summary = f"Foundational stage for {target_role}. Confirm any existing skills and start with the highest-priority core gaps one week at a time."

    return AISkillAnalysis(
        missing_technical_skills=missing[:10],
        weak_areas=weak[:8],
        readiness_summary=summary,
        priority_skills=priorities,
        recommended_projects=projects,
        contextual_recommendations=tips,
        mode="deterministic",
        model=None,
    )


async def _run_groq_skill_analysis(
    settings: Settings,
    target_role: str,
    classified: list[ClassifiedSkillItem],
    readiness_score: int,
) -> AISkillAnalysis:
    fallback = _build_deterministic_ai_analysis(target_role, classified, readiness_score)
    if not settings.groq_api_key:
        return fallback

    skill_lines = [
        f"- {s.skill}: importance={s.importance}, required={s.required_proficiency}, "
        f"current={s.current_proficiency} (source={s.proficiency_source}, confirmed={s.user_confirmed}, "
        f"gap={s.gap_score})"
        for s in classified
    ]
    messages = [
        {
            "role": "system",
            "content": (
                "You are a Senior AI Learning Systems Engineer. Analyze a candidate's skill gaps "
                "for their target role and return ONLY valid JSON matching the exact schema:\n"
                "{\n"
                '  "missing_technical_skills": ["..."],\n'
                '  "weak_areas": ["..."],\n'
                '  "readiness_summary": "qualitative summary without claiming invented scores",\n'
                '  "priority_skills": ["..."],\n'
                '  "recommended_projects": [{"title": "...", "description": "...", '
                '"skills_practiced": ["..."], "difficulty": "beginner|intermediate|advanced", "estimated_hours": 10}],\n'
                '  "contextual_recommendations": ["..."]\n'
                "}\n"
                "Rules:\n"
                "- Do NOT invent courses, URLs, or numeric readiness percentages.\n"
                "- Do NOT claim a skill is Strong or Intermediate if source is resume_unverified or profile_unverified.\n"
                "- Keep advice practical, concise, and tailored to the provided gaps."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Target role: {target_role}\n"
                f"Backend-calculated readiness (reference only, do not recalculate): {readiness_score}%\n"
                "Skills classification:\n" + "\n".join(skill_lines)
            ),
        },
    ]

    groq = GroqService(settings, client_factory=httpx.AsyncClient)
    try:
        result = await groq.structured_completion_with_usage(
            messages,
            GroqSkillAnalysisPayload,
            temperature=0.25,
            max_tokens=1400,
            timeout=40.0,
        )
        data = result.data
        return AISkillAnalysis(
            missing_technical_skills=data.missing_technical_skills or fallback.missing_technical_skills,
            weak_areas=data.weak_areas or fallback.weak_areas,
            readiness_summary=data.readiness_summary or fallback.readiness_summary,
            priority_skills=data.priority_skills or fallback.priority_skills,
            recommended_projects=data.recommended_projects or fallback.recommended_projects,
            contextual_recommendations=data.contextual_recommendations or fallback.contextual_recommendations,
            mode="ai",
            model=result.model,
        )
    except (GroqServiceError, Exception):  # noqa: BLE001
        logger.warning("Groq skill analysis failed or returned invalid JSON; using deterministic fallback", exc_info=True)
        return fallback


async def analyze_user_skill_gaps(
    session: AsyncSession,
    *,
    user_id: UUID,
    settings: Settings,
    target_role: str | None = None,
    target_job_id: UUID | None = None,
    current_skills_override: list[str] | None = None,
    include_ai: bool = True,
) -> SkillAnalysisResponse:
    profile = await session.get(Profile, user_id)
    job: Job | None = None
    if target_job_id is not None:
        job = await session.get(Job, target_job_id)
        if job is None:
            raise PlannerNotFoundError("Target job not found.")

    role_input = (target_role or (job.title if job else "") or (profile.target_role if profile else "") or "Backend Developer").strip()
    resolved_role, requirements = _extract_target_requirements(role_input, job=job)

    assessments = await list_user_assessments(session, user_id)
    assessment_map = {a.skill.lower(): a for a in assessments}
    resume_skills = await _load_resume_detected_skills(session, user_id)

    raw_profile_skills = (
        current_skills_override
        if current_skills_override is not None
        else list(profile.skills or []) if profile else []
    )
    profile_skill_set = {s.lower() for s in canonicalize_skills(raw_profile_skills)}

    courses = await ensure_verified_courses_seeded(session)
    course_map = _courses_for_skill_map(courses)

    classified: list[ClassifiedSkillItem] = []
    counts = SkillClassificationCounts()
    total_weight = 0.0
    achieved_weight = 0.0

    for skill, importance in requirements:
        key = skill.lower()
        required_prof = REQUIRED_PROFICIENCY[importance]
        req_score = PROFICIENCY_SCORE[required_prof]
        weight = IMPORTANCE_WEIGHT[importance]
        total_weight += weight

        assessment = assessment_map.get(key)
        resume_mentioned = key in resume_skills
        in_profile = key in profile_skill_set

        if assessment is not None:
            current_prof: ProficiencyLevel = assessment.proficiency  # type: ignore[assignment]
            source: SkillSource = (
                assessment.source  # type: ignore[assignment]
                if assessment.source in {"user_confirmed", "assessment", "roadmap_completed", "profile_unverified"}
                else "user_confirmed"
            )
            confirmed = bool(assessment.user_confirmed)
            needs_confirmation = not confirmed and current_prof != "missing"
            confidence = assessment.confidence_score
            evidence = assessment.evidence_notes
        elif in_profile or resume_mentioned:
            # STRICT RULE: Never infer Intermediate or Strong from resume/profile keywords alone!
            current_prof = "beginner"
            source = "profile_unverified" if in_profile else "resume_unverified"
            confirmed = False
            needs_confirmation = True
            confidence = CONFIDENCE_BY_SOURCE[source]["beginner"]
            evidence = (
                "Listed on profile (unverified — confirm your proficiency)."
                if in_profile
                else "Detected in resume keywords only (unverified — confirm your proficiency)."
            )
        else:
            current_prof = "missing"
            source = "missing"
            confirmed = False
            needs_confirmation = False
            confidence = 0
            evidence = ""

        achieved_score = PROFICIENCY_SCORE[current_prof]
        ratio = min(1.0, achieved_score / req_score) if req_score > 0 else 1.0
        achieved_weight += weight * ratio

        gap_score = max(0, req_score - achieved_score)
        priority = _deterministic_priority(importance, current_prof, required_prof)

        skill_courses = [_course_out(c) for c in course_map.get(key, [])[:4]]
        classified.append(
            ClassifiedSkillItem(
                skill=skill,
                importance=importance,  # type: ignore[arg-type]
                required_proficiency=required_prof,
                current_proficiency=current_prof,
                proficiency_source=source,
                user_confirmed=confirmed,
                needs_confirmation=needs_confirmation,
                resume_mentioned=resume_mentioned,
                gap_score=gap_score,
                priority=priority,  # type: ignore[arg-type]
                confidence_score=confidence,
                evidence_notes=evidence,
                courses=skill_courses,
            )
        )

        counts.total += 1
        if current_prof == "strong":
            counts.strong += 1
        elif current_prof == "intermediate":
            counts.intermediate += 1
        elif current_prof == "beginner":
            counts.beginner += 1
        else:
            counts.missing += 1
        if needs_confirmation:
            counts.unconfirmed += 1

    # Deterministic backend readiness calculation (never trusted to LLM).
    readiness_score = round((achieved_weight / total_weight) * 100) if total_weight > 0 else 0

    classified.sort(
        key=lambda item: (
            {"high": 0, "medium": 1, "low": 2}[item.priority],
            -item.gap_score,
            item.skill,
        )
    )

    ai_analysis = (
        await _run_groq_skill_analysis(settings, resolved_role, classified, readiness_score)
        if include_ai
        else _build_deterministic_ai_analysis(resolved_role, classified, readiness_score)
    )

    unverified_notice = ""
    if counts.unconfirmed > 0:
        unverified_notice = (
            f"{counts.unconfirmed} skill(s) appear in your resume or profile without a confirmed "
            "self-assessment. They are temporarily capped at Beginner until you confirm your level."
        )

    return SkillAnalysisResponse(
        target_role=resolved_role,
        target_job_id=job.id if job else None,
        target_job_title=f"{job.title} at {job.company}" if job else None,
        readiness_score=readiness_score,
        counts=counts,
        skills=classified,
        ai_analysis=ai_analysis,
        unverified_notice=unverified_notice,
        disclaimer=DISCLAIMER,
        analyzed_at=datetime.now(UTC),
    )


def _select_verified_course_ids(
    focus_skills: list[str],
    course_map: dict[str, list[Course]],
    limit: int = 4,
) -> list[str]:
    selected: list[str] = []
    seen_ids: set[str] = set()
    # First pass: try diverse resource types (docs, course, youtube, tutorial, project)
    for skill in focus_skills:
        candidates = course_map.get(skill.lower(), [])
        for preferred_type in ("docs", "course", "youtube", "tutorial", "project"):
            for course in candidates:
                cid = str(course.id)
                if course.resource_type == preferred_type and cid not in seen_ids:
                    seen_ids.add(cid)
                    selected.append(cid)
                    break
            if len(selected) >= limit:
                return selected
    for skill in focus_skills:
        for course in course_map.get(skill.lower(), []):
            cid = str(course.id)
            if cid not in seen_ids:
                seen_ids.add(cid)
                selected.append(cid)
                if len(selected) >= limit:
                    return selected
    return selected


def _build_daily_tasks_for_skills(
    focus_skills: list[str],
    hours_per_week: int,
    week_number: int,
    is_capstone: bool = False,
) -> list[dict[str, Any]]:
    days = ["Mon", "Tue", "Wed", "Thu", "Fri"]
    total_minutes = max(60, hours_per_week * 60)
    per_day = max(30, min(180, round(total_minutes / len(days))))
    primary = focus_skills[0] if focus_skills else "core concepts"
    secondary = focus_skills[1] if len(focus_skills) > 1 else primary

    if is_capstone:
        specs = [
            ("Day 1", f"Design architecture and scope for {primary} milestone", primary, "project"),
            ("Day 2", f"Implement core feature using {primary}", primary, "project"),
            ("Day 3", f"Integrate {secondary} with validation and error handling", secondary, "practice"),
            ("Day 4", "Write automated tests and clean up edge cases", primary, "practice"),
            ("Day 5", "Document README, demo outcomes, and review progress", secondary, "review"),
        ]
    else:
        specs = [
            ("Day 1", f"Study {primary} official docs and core fundamentals", primary, "learn"),
            ("Day 2", f"Complete guided exercises for {primary}", primary, "practice"),
            ("Day 3", f"Explore {secondary} concepts and real-world patterns", secondary, "learn"),
            ("Day 4", f"Build a mini-feature applying {primary} and {secondary}", primary, "project"),
            ("Day 5", f"Review notes, quiz yourself on {primary}, and log takeaways", primary, "review"),
        ]

    return [
        {
            "id": f"w{week_number}-d{idx}-{uuid.uuid4().hex[:6]}",
            "day": f"{day_label} ({days[idx - 1]})",
            "title": title,
            "skill": skill,
            "duration_minutes": per_day,
            "kind": kind,
            "completed": False,
        }
        for idx, (day_label, title, skill, kind) in enumerate(specs, start=1)
    ]


def _build_deterministic_modules(
    analysis: SkillAnalysisResponse,
    hours_per_week: int,
    duration_weeks: int,
    career_priorities: list[str],
    course_map: dict[str, list[Course]],
) -> tuple[str, str, list[dict[str, Any]]]:
    prioritized_gaps = [s for s in analysis.skills if s.gap_score > 0]
    if not prioritized_gaps:
        prioritized_gaps = list(analysis.skills)

    weeks = max(1, min(24, duration_weeks))
    chunk_size = max(1, min(2, (len(prioritized_gaps) + max(1, weeks - 1) - 1) // max(1, weeks - 1)))
    modules: list[dict[str, Any]] = []
    priority_label = ", ".join(career_priorities[:2]) if career_priorities else "job readiness"

    skill_cursor = 0
    for week in range(1, weeks + 1):
        is_final_week = week == weeks and weeks >= 3
        if is_final_week:
            anchor = [s.skill for s in prioritized_gaps[:3]] or [analysis.target_role]
            title = f"Week {week}: Portfolio Milestone & Interview Readiness"
            weekly_goal = (
                f"Ship a verifiable project combining {', '.join(anchor[:2])} and prepare concise "
                "trade-off stories for interviews."
            )
            priority = "medium"
            daily_tasks = _build_daily_tasks_for_skills(anchor, hours_per_week, week, is_capstone=True)
            exercises = [
                f"Publish a working repository demonstrating {', '.join(anchor[:2])}.",
                "Run a self-review checking tests, edge cases, and README clarity.",
                "Draft 3 STAR stories highlighting your implementation decisions.",
            ]
            milestone = f"Deployable {analysis.target_role} portfolio milestone with README and tests."
            course_ids = _select_verified_course_ids(anchor, course_map, limit=4)
            focus_skills = anchor[:3]
        else:
            batch = prioritized_gaps[skill_cursor : skill_cursor + chunk_size]
            if not batch:
                batch = prioritized_gaps[:1]
            else:
                skill_cursor += chunk_size
            focus_skills = [item.skill for item in batch]
            top_priority = (
                "high"
                if any(item.priority == "high" for item in batch)
                else "medium"
                if any(item.priority == "medium" for item in batch)
                else "low"
            )
            title = f"Week {week}: Master {', '.join(focus_skills)}"
            weekly_goal = (
                f"Move {', '.join(focus_skills)} closer to role-required proficiency with "
                f"focused practice ({hours_per_week} hrs/week)."
            )
            daily_tasks = _build_daily_tasks_for_skills(focus_skills, hours_per_week, week)
            exercises = [
                f"Implement one practical exercise using {skill} without copying tutorial code."
                for skill in focus_skills
            ]
            milestone = f"Working mini-build demonstrating {focus_skills[0]} fundamentals."
            course_ids = _select_verified_course_ids(focus_skills, course_map, limit=4)
            priority = top_priority

        modules.append(
            {
                "week_number": week,
                "order_index": week - 1,
                "title": title,
                "weekly_goal": weekly_goal,
                "focus_skills": focus_skills,
                "priority": priority,
                "estimated_hours": hours_per_week,
                "daily_tasks": daily_tasks,
                "practical_exercises": exercises,
                "project_milestone": milestone,
                "course_ids": course_ids,
            }
        )

    plan_title = f"{analysis.target_role} — {weeks}-Week Learning Plan"
    summary = (
        f"Personalized {weeks}-week roadmap ({hours_per_week} hrs/week) targeting "
        f"{len([s for s in analysis.skills if s.gap_score > 0])} remaining skill gaps with focus on "
        f"{priority_label}. Readiness score ({analysis.readiness_score}%) and progress are calculated "
        "deterministically from your confirmed assessments and completed topics."
    )
    return plan_title, summary, modules


async def _try_groq_roadmap_enrichment(
    settings: Settings,
    analysis: SkillAnalysisResponse,
    hours_per_week: int,
    duration_weeks: int,
    career_priorities: list[str],
    course_map: dict[str, list[Course]],
) -> tuple[str, str, list[dict[str, Any]], str, str | None]:
    det_title, det_summary, det_modules = _build_deterministic_modules(
        analysis, hours_per_week, duration_weeks, career_priorities, course_map
    )
    if not settings.groq_api_key:
        return det_title, det_summary, det_modules, "deterministic", None

    gap_summary = [
        f"- {s.skill} (importance={s.importance}, required={s.required_proficiency}, "
        f"current={s.current_proficiency}, priority={s.priority})"
        for s in analysis.skills
        if s.gap_score > 0
    ][:12]

    messages = [
        {
            "role": "system",
            "content": (
                "You are a Senior AI Learning Systems Engineer. Design a personalized weekly learning roadmap "
                "and return ONLY valid JSON matching:\n"
                "{\n"
                '  "title": "...",\n'
                '  "summary": "...",\n'
                '  "modules": [{\n'
                '    "week_number": 1,\n'
                '    "title": "...",\n'
                '    "weekly_goal": "...",\n'
                '    "focus_skills": ["..."],\n'
                '    "daily_tasks": [{"day": "Day 1 (Mon)", "title": "...", "skill": "...", "duration_minutes": 60, "kind": "learn|practice|project|review"}],\n'
                '    "practical_exercises": ["..."],\n'
                '    "project_milestone": "..."\n'
                "  }]\n"
                "}\n"
                "Strict rules:\n"
                "- Do NOT invent courses, URLs, or numeric readiness percentages.\n"
                f"- Create exactly {duration_weeks} weekly modules fitting {hours_per_week} hours/week.\n"
                "- Include concrete practical exercises and a clear project milestone per week."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Target role: {analysis.target_role}\n"
                f"Available hours/week: {hours_per_week}\n"
                f"Duration: {duration_weeks} weeks\n"
                f"Career priorities: {', '.join(career_priorities) or 'job readiness, practical projects'}\n"
                "Skill gaps to address:\n"
                + ("\n".join(gap_summary) if gap_summary else "Focus on depth, architecture, and portfolio proof.")
            ),
        },
    ]

    groq = GroqService(settings, client_factory=httpx.AsyncClient)
    try:
        result = await groq.structured_completion_with_usage(
            messages,
            GroqRoadmapPayload,
            temperature=0.3,
            max_tokens=1800,
            timeout=40.0,
        )
        payload = result.data
        priority_lookup = {s.skill.lower(): s.priority for s in analysis.skills}
        validated_modules: list[dict[str, Any]] = []
        for idx, mod in enumerate(payload.modules[:duration_weeks]):
            week_num = idx + 1
            focus = canonicalize_skills(mod.focus_skills) or list(mod.focus_skills[:4])
            if not focus and idx < len(det_modules):
                focus = det_modules[idx]["focus_skills"]
            tasks = [
                {
                    "id": f"w{week_num}-d{t_idx}-{uuid.uuid4().hex[:6]}",
                    "day": t.day,
                    "title": t.title,
                    "skill": _canonical_name(t.skill) if t.skill else (focus[0] if focus else ""),
                    "duration_minutes": t.duration_minutes,
                    "kind": t.kind,
                    "completed": False,
                }
                for t_idx, t in enumerate(mod.daily_tasks, start=1)
            ]
            if not tasks:
                tasks = _build_daily_tasks_for_skills(focus, hours_per_week, week_num)

            derived_priority = "medium"
            priorities_in_mod = [priority_lookup.get(s.lower()) for s in focus]
            if "high" in priorities_in_mod:
                derived_priority = "high"
            elif "low" in priorities_in_mod and "medium" not in priorities_in_mod:
                derived_priority = "low"

            validated_modules.append(
                {
                    "week_number": week_num,
                    "order_index": idx,
                    "title": mod.title,
                    "weekly_goal": mod.weekly_goal,
                    "focus_skills": focus,
                    "priority": derived_priority,
                    "estimated_hours": hours_per_week,
                    "daily_tasks": tasks,
                    "practical_exercises": list(mod.practical_exercises),
                    "project_milestone": mod.project_milestone,
                    # Backend ALWAYS resolves verified course IDs from DB catalog!
                    "course_ids": _select_verified_course_ids(focus, course_map, limit=4),
                }
            )
        return payload.title, payload.summary, validated_modules, "ai", result.model
    except (GroqServiceError, Exception):  # noqa: BLE001
        logger.warning("Groq roadmap generation failed or invalid JSON; using deterministic planner", exc_info=True)
        return det_title, det_summary, det_modules, "deterministic", None


async def _hydrate_roadmap(
    session: AsyncSession,
    roadmap: LearningRoadmap,
) -> LearningRoadmapOut:
    modules = (
        await session.execute(
            select(RoadmapModule)
            .where(RoadmapModule.roadmap_id == roadmap.id, RoadmapModule.user_id == roadmap.user_id)
            .order_by(RoadmapModule.order_index.asc())
        )
    ).scalars().all()

    progress_rows = (
        await session.execute(
            select(UserProgress).where(
                UserProgress.roadmap_id == roadmap.id,
                UserProgress.user_id == roadmap.user_id,
            )
        )
    ).scalars().all()
    progress_by_key = {(p.module_id, p.topic_key): p for p in progress_rows}

    all_course_ids: set[UUID] = set()
    for mod in modules:
        for cid in mod.course_ids or []:
            try:
                all_course_ids.add(UUID(str(cid)))
            except ValueError:
                continue

    courses_by_id: dict[str, CourseOut] = {}
    if all_course_ids:
        course_rows = (
            await session.execute(select(Course).where(Course.id.in_(all_course_ids)))
        ).scalars().all()
        courses_by_id = {str(c.id): _course_out(c) for c in course_rows}

    module_outs: list[RoadmapModuleOut] = []
    total_tasks = 0
    completed_tasks = 0

    for mod in modules:
        tasks_out: list[DailyTaskItem] = []
        for raw_task in mod.daily_tasks or []:
            t_id = str(raw_task.get("id") or "")
            p_row = progress_by_key.get((mod.id, t_id))
            is_done = bool(raw_task.get("completed")) or (p_row is not None and p_row.status == "completed")
            tasks_out.append(
                DailyTaskItem(
                    id=t_id,
                    day=str(raw_task.get("day") or ""),
                    title=str(raw_task.get("title") or ""),
                    skill=str(raw_task.get("skill") or ""),
                    duration_minutes=int(raw_task.get("duration_minutes") or 60),
                    kind=raw_task.get("kind") if raw_task.get("kind") in {"learn", "practice", "project", "review"} else "learn",
                    completed=is_done,
                    hours_spent=float(p_row.hours_spent) if p_row else 0.0,
                    notes=str(p_row.notes) if p_row else "",
                )
            )
        mod_total = len(tasks_out)
        mod_done = sum(1 for t in tasks_out if t.completed)
        total_tasks += mod_total
        completed_tasks += mod_done
        mod_courses = [courses_by_id[str(cid)] for cid in (mod.course_ids or []) if str(cid) in courses_by_id]

        module_outs.append(
            RoadmapModuleOut(
                id=mod.id,
                roadmap_id=mod.roadmap_id,
                week_number=mod.week_number,
                order_index=mod.order_index,
                title=mod.title,
                weekly_goal=mod.weekly_goal,
                focus_skills=list(mod.focus_skills or []),
                priority=mod.priority,  # type: ignore[arg-type]
                estimated_hours=mod.estimated_hours,
                daily_tasks=tasks_out,
                practical_exercises=list(mod.practical_exercises or []),
                project_milestone=mod.project_milestone,
                courses=mod_courses,
                status=mod.status,  # type: ignore[arg-type]
                progress_pct=mod.progress_pct,
                completed_tasks=mod_done,
                total_tasks=mod_total,
            )
        )

    ai_dict = dict(roadmap.ai_analysis or {})
    try:
        ai_obj = AISkillAnalysis.model_validate(ai_dict)
    except Exception:  # noqa: BLE001
        ai_obj = AISkillAnalysis()

    return LearningRoadmapOut(
        id=roadmap.id,
        target_role=roadmap.target_role,
        target_job_id=roadmap.target_job_id,
        title=roadmap.title,
        summary=roadmap.summary,
        hours_per_week=roadmap.hours_per_week,
        duration_weeks=roadmap.duration_weeks,
        career_priorities=list(roadmap.career_priorities or []),
        ai_analysis=ai_obj,
        readiness_score=roadmap.readiness_score,
        progress_pct=roadmap.progress_pct,
        total_tasks=total_tasks,
        completed_tasks=completed_tasks,
        generation_mode=roadmap.generation_mode if roadmap.generation_mode in {"ai", "deterministic"} else "deterministic",
        generation_model=roadmap.generation_model,
        version=roadmap.version,
        is_active=roadmap.is_active,
        status=roadmap.status if roadmap.status in {"active", "completed", "archived"} else "active",
        modules=module_outs,
        created_at=roadmap.created_at,
        updated_at=roadmap.updated_at,
    )


async def generate_learning_roadmap(
    session: AsyncSession,
    *,
    user_id: UUID,
    payload: LearningRoadmapGenerateRequest,
    settings: Settings,
    version: int = 1,
    archive_existing: bool = True,
) -> LearningRoadmapOut:
    courses = await ensure_verified_courses_seeded(session)
    course_map = _courses_for_skill_map(courses)

    analysis = await analyze_user_skill_gaps(
        session,
        user_id=user_id,
        settings=settings,
        target_role=payload.target_role,
        target_job_id=payload.target_job_id,
        current_skills_override=payload.current_skills or None,
        include_ai=payload.include_ai,
    )

    if payload.include_ai:
        title, summary, mod_specs, gen_mode, gen_model = await _try_groq_roadmap_enrichment(
            settings,
            analysis,
            payload.hours_per_week,
            payload.duration_weeks,
            payload.career_priorities,
            course_map,
        )
    else:
        title, summary, mod_specs = _build_deterministic_modules(
            analysis,
            payload.hours_per_week,
            payload.duration_weeks,
            payload.career_priorities,
            course_map,
        )
        gen_mode, gen_model = "deterministic", None

    if archive_existing:
        old_rows = (
            await session.execute(
                select(LearningRoadmap).where(
                    LearningRoadmap.user_id == user_id,
                    LearningRoadmap.is_active.is_(True),
                )
            )
        ).scalars().all()
        for old in old_rows:
            old.is_active = False
            if old.status == "active":
                old.status = "archived"

    roadmap = LearningRoadmap(
        user_id=user_id,
        target_role=analysis.target_role,
        target_job_id=analysis.target_job_id,
        title=title,
        summary=summary,
        hours_per_week=payload.hours_per_week,
        duration_weeks=len(mod_specs),
        career_priorities=list(payload.career_priorities),
        ai_analysis=analysis.ai_analysis.model_dump(),
        readiness_score=analysis.readiness_score,
        progress_pct=0,
        generation_mode=gen_mode,
        generation_model=gen_model,
        version=version,
        is_active=True,
        status="active",
    )
    session.add(roadmap)
    await session.flush()

    for spec in mod_specs:
        mod = RoadmapModule(
            roadmap_id=roadmap.id,
            user_id=user_id,
            week_number=spec["week_number"],
            order_index=spec["order_index"],
            title=spec["title"],
            weekly_goal=spec["weekly_goal"],
            focus_skills=spec["focus_skills"],
            priority=spec["priority"],
            estimated_hours=spec["estimated_hours"],
            daily_tasks=spec["daily_tasks"],
            practical_exercises=spec["practical_exercises"],
            project_milestone=spec["project_milestone"],
            course_ids=spec["course_ids"],
            status="not_started",
            progress_pct=0,
        )
        session.add(mod)

    await session.commit()
    await session.refresh(roadmap)
    return await _hydrate_roadmap(session, roadmap)


async def list_learning_roadmaps(
    session: AsyncSession,
    user_id: UUID,
    limit: int = 20,
) -> list[LearningRoadmapOut]:
    rows = (
        await session.execute(
            select(LearningRoadmap)
            .where(LearningRoadmap.user_id == user_id)
            .order_by(LearningRoadmap.is_active.desc(), LearningRoadmap.updated_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return [await _hydrate_roadmap(session, r) for r in rows]


async def get_learning_roadmap_owned(
    session: AsyncSession,
    roadmap_id: UUID,
    user_id: UUID,
) -> LearningRoadmap:
    row = (
        await session.execute(
            select(LearningRoadmap).where(
                LearningRoadmap.id == roadmap_id,
                LearningRoadmap.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise PlannerNotFoundError("Learning roadmap not found.")
    return row


async def get_latest_learning_roadmap(
    session: AsyncSession,
    user_id: UUID,
) -> LearningRoadmapOut | None:
    row = (
        await session.execute(
            select(LearningRoadmap)
            .where(LearningRoadmap.user_id == user_id)
            .order_by(LearningRoadmap.is_active.desc(), LearningRoadmap.updated_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if row is None:
        return None
    return await _hydrate_roadmap(session, row)


async def delete_learning_roadmap(
    session: AsyncSession,
    roadmap_id: UUID,
    user_id: UUID,
) -> None:
    row = await get_learning_roadmap_owned(session, roadmap_id, user_id)
    await session.delete(row)
    await session.commit()


async def _promote_skill_if_covered(
    session: AsyncSession,
    *,
    user_id: UUID,
    skill: str,
    modules: list[RoadmapModule],
) -> bool:
    """Promote skill proficiency deterministically when all roadmap tasks for that skill are done."""
    if not skill:
        return False
    canonical = _canonical_name(skill)
    skill_low = canonical.lower()

    matching_tasks = [
        task
        for mod in modules
        for task in (mod.daily_tasks or [])
        if str(task.get("skill") or "").strip().lower() == skill_low
    ]
    if not matching_tasks or not all(bool(t.get("completed")) for t in matching_tasks):
        return False

    existing = (
        await session.execute(
            select(SkillAssessment).where(
                SkillAssessment.user_id == user_id,
                SkillAssessment.skill == canonical,
            )
        )
    ).scalar_one_or_none()

    now = datetime.now(UTC)
    if existing is None:
        session.add(
            SkillAssessment(
                user_id=user_id,
                skill=canonical,
                proficiency="beginner",
                confidence_score=CONFIDENCE_BY_SOURCE["roadmap_completed"]["beginner"],
                source="roadmap_completed",
                evidence_notes="Completed all scheduled roadmap topics for this skill. Confirm to promote further.",
                user_confirmed=False,
                last_assessed_at=now,
            )
        )
        return True

    if existing.proficiency == "missing":
        existing.proficiency = "beginner"
        existing.confidence_score = CONFIDENCE_BY_SOURCE["roadmap_completed"]["beginner"]
        existing.source = "roadmap_completed"
        existing.last_assessed_at = now
        return True
    if existing.proficiency == "beginner" and not existing.user_confirmed:
        existing.proficiency = "intermediate"
        existing.confidence_score = CONFIDENCE_BY_SOURCE["roadmap_completed"]["intermediate"]
        existing.source = "roadmap_completed"
        existing.last_assessed_at = now
        return True
    return False


async def _contextual_adaptation_tips(
    settings: Settings,
    target_role: str,
    updated_skill: str,
    remaining_gaps: list[str],
    progress_pct: int,
    readiness_score: int,
    include_ai: bool,
) -> tuple[list[str], str]:
    fallback = []
    if updated_skill and updated_skill not in remaining_gaps:
        fallback.append(f"Nice work covering {updated_skill}. Confirm your updated proficiency on the Skill Gap dashboard.")
    if remaining_gaps:
        fallback.append(f"Up next: prioritize {remaining_gaps[0]} to keep raising readiness for {target_role}.")
        if len(remaining_gaps) > 1:
            fallback.append(f"After that, reinforce {remaining_gaps[1]} with a hands-on exercise or mini-project.")
    else:
        fallback.append(f"All tracked skill gaps for {target_role} are covered. Shift focus to portfolio polish and interviews.")

    if not include_ai or not settings.groq_api_key:
        return fallback, "deterministic"

    messages = [
        {
            "role": "system",
            "content": (
                "Return ONLY valid JSON: {\"contextual_recommendations\": [\"tip 1\", \"tip 2\"]}. "
                "Give 2-3 concise, practical next-step recommendations without inventing courses, URLs, or numeric scores."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Target role: {target_role}\n"
                f"Topic skill just updated: {updated_skill or 'general'}\n"
                f"Roadmap completion: {progress_pct}%\n"
                f"Readiness score: {readiness_score}%\n"
                f"Remaining skill gaps: {', '.join(remaining_gaps[:6]) or 'none'}"
            ),
        },
    ]
    groq = GroqService(settings, client_factory=httpx.AsyncClient)
    try:
        res = await groq.structured_completion_with_usage(
            messages, GroqContextualTipPayload, temperature=0.3, max_tokens=500, timeout=25.0
        )
        return res.data.contextual_recommendations, "ai"
    except (GroqServiceError, Exception):  # noqa: BLE001
        return fallback, "deterministic"


async def update_topic_progress_and_adapt(
    session: AsyncSession,
    *,
    user_id: UUID,
    roadmap_id: UUID,
    module_id: UUID,
    topic_key: str,
    payload: TopicProgressUpdateRequest,
    settings: Settings,
) -> DynamicTopicUpdateResponse:
    roadmap = await get_learning_roadmap_owned(session, roadmap_id, user_id)
    modules = (
        await session.execute(
            select(RoadmapModule)
            .where(RoadmapModule.roadmap_id == roadmap.id, RoadmapModule.user_id == user_id)
            .order_by(RoadmapModule.order_index.asc())
        )
    ).scalars().all()

    target_mod = next((m for m in modules if m.id == module_id), None)
    if target_mod is None:
        raise PlannerNotFoundError("Roadmap module not found.")

    found = False
    updated_skill = ""
    new_tasks: list[dict[str, Any]] = []
    desired_completed = payload.completed
    if desired_completed is None and payload.status is not None:
        desired_completed = payload.status == "completed"

    for raw_task in target_mod.daily_tasks or []:
        task = dict(raw_task)
        if str(task.get("id")) == topic_key:
            found = True
            updated_skill = str(task.get("skill") or "")
            if desired_completed is not None:
                task["completed"] = desired_completed
        new_tasks.append(task)

    if not found:
        raise PlannerNotFoundError("Topic task not found in module.")

    target_mod.daily_tasks = new_tasks
    resolved_status = (
        payload.status
        if payload.status is not None
        else ("completed" if desired_completed else "not_started")
    )

    progress_row = (
        await session.execute(
            select(UserProgress).where(
                UserProgress.user_id == user_id,
                UserProgress.module_id == target_mod.id,
                UserProgress.topic_key == topic_key,
            )
        )
    ).scalar_one_or_none()
    now = datetime.now(UTC)
    if progress_row is None:
        progress_row = UserProgress(
            user_id=user_id,
            roadmap_id=roadmap.id,
            module_id=target_mod.id,
            topic_key=topic_key,
            skill=updated_skill,
            status=resolved_status,
            hours_spent=float(payload.hours_spent or 0.0),
            notes=(payload.notes or "").strip(),
            completed_at=now if resolved_status == "completed" else None,
        )
        session.add(progress_row)
    else:
        progress_row.status = resolved_status
        progress_row.skill = updated_skill or progress_row.skill
        if payload.hours_spent is not None:
            progress_row.hours_spent = float(payload.hours_spent)
        if payload.notes is not None:
            progress_row.notes = payload.notes.strip()
        progress_row.completed_at = now if resolved_status == "completed" else None

    # Deterministically recompute module progress and status.
    mod_total = len(new_tasks)
    mod_done = sum(1 for t in new_tasks if bool(t.get("completed")))
    target_mod.progress_pct = round((mod_done / mod_total) * 100) if mod_total else 0
    if mod_done == 0:
        target_mod.status = "not_started"
    elif mod_done >= mod_total:
        target_mod.status = "completed"
    else:
        target_mod.status = "in_progress"

    # Check if completing this topic covered all scheduled tasks for its skill.
    promoted_skills: list[str] = []
    if (
        resolved_status == "completed"
        and updated_skill
        and await _promote_skill_if_covered(
            session, user_id=user_id, skill=updated_skill, modules=list(modules)
        )
    ):
        promoted_skills.append(_canonical_name(updated_skill))

    await session.flush()

    # Recalculate remaining skill gaps deterministically.
    recalculated = await analyze_user_skill_gaps(
        session,
        user_id=user_id,
        settings=settings,
        target_role=roadmap.target_role,
        target_job_id=roadmap.target_job_id,
        include_ai=False,
    )
    priority_by_skill = {s.skill.lower(): s.priority for s in recalculated.skills}
    remaining_gaps = [s.skill for s in recalculated.skills if s.gap_score > 0]

    # Dynamically adjust future incomplete modules' priority based on updated skill gaps.
    adjusted_priorities: dict[str, str] = {}
    all_total = 0
    all_done = 0
    for mod in modules:
        tasks = mod.daily_tasks or []
        all_total += len(tasks)
        all_done += sum(1 for t in tasks if bool(t.get("completed")))
        if mod.status != "completed":
            mod_priorities = [priority_by_skill.get(str(s).lower()) for s in (mod.focus_skills or [])]
            if "high" in mod_priorities:
                new_prio = "high"
            elif "medium" in mod_priorities:
                new_prio = "medium"
            else:
                new_prio = "low"
            if mod.priority != new_prio:
                mod.priority = new_prio
            adjusted_priorities[str(mod.id)] = new_prio

    roadmap.progress_pct = round((all_done / all_total) * 100) if all_total else 0
    roadmap.readiness_score = recalculated.readiness_score
    roadmap.status = "completed" if roadmap.progress_pct == 100 and all_total > 0 else "active"

    tips, tip_mode = await _contextual_adaptation_tips(
        settings,
        roadmap.target_role,
        updated_skill,
        remaining_gaps,
        roadmap.progress_pct,
        roadmap.readiness_score,
        include_ai=payload.include_ai_recommendations,
    )

    ai_dict = dict(roadmap.ai_analysis or {})
    ai_dict["contextual_recommendations"] = tips
    roadmap.ai_analysis = ai_dict

    if target_mod.status == "completed":
        await create_notification(
            session,
            user_id=user_id,
            notification_type="learning_milestone",
            severity="success",
            title=f"Module completed: {target_mod.title}"[:160],
            message=(
                f"Week {target_mod.week_number} complete. Roadmap progress is now "
                f"{roadmap.progress_pct}% (readiness {roadmap.readiness_score}%)."
            ),
            action_url="/app/roadmap",
            dedupe_key=f"module_done:{target_mod.id}",
            metadata={"roadmap_id": str(roadmap.id), "module_id": str(target_mod.id)},
        )
    if roadmap.status == "completed":
        await create_notification(
            session,
            user_id=user_id,
            notification_type="learning_milestone",
            severity="success",
            title=f"Roadmap completed: {roadmap.target_role}"[:160],
            message="All scheduled modules are complete! Update your skills or generate your next plan.",
            action_url="/app/roadmap",
            dedupe_key=f"roadmap_done:{roadmap.id}",
            metadata={"roadmap_id": str(roadmap.id)},
        )
    for promoted in promoted_skills:
        await create_notification(
            session,
            user_id=user_id,
            notification_type="learning_milestone",
            severity="info",
            title=f"Skill milestone: {promoted}"[:160],
            message=f"All scheduled tasks for {promoted} are done. Confirm your new proficiency level.",
            action_url="/app/skill-gap",
            dedupe_key=f"skill_promoted:{roadmap.id}:{promoted.lower()}",
            metadata={"skill": promoted},
        )

    await session.commit()
    await session.refresh(roadmap)
    hydrated = await _hydrate_roadmap(session, roadmap)

    return DynamicTopicUpdateResponse(
        roadmap=hydrated,
        updated_module_id=target_mod.id,
        updated_topic_key=topic_key,
        updated_skill=updated_skill,
        recalculated_readiness_score=recalculated.readiness_score,
        remaining_gaps=remaining_gaps,
        promoted_skills=promoted_skills,
        adjusted_module_priorities=adjusted_priorities,  # type: ignore[arg-type]
        contextual_recommendations=tips,
        recommendation_mode=tip_mode,  # type: ignore[arg-type]
    )


async def regenerate_learning_roadmap(
    session: AsyncSession,
    *,
    user_id: UUID,
    roadmap_id: UUID,
    payload: LearningRoadmapRegenerateRequest,
    settings: Settings,
) -> LearningRoadmapOut:
    existing = await get_learning_roadmap_owned(session, roadmap_id, user_id)
    gen_request = LearningRoadmapGenerateRequest(
        target_role=existing.target_role,
        target_job_id=existing.target_job_id,
        hours_per_week=payload.hours_per_week or existing.hours_per_week,
        duration_weeks=payload.duration_weeks or existing.duration_weeks,
        career_priorities=(
            payload.career_priorities
            if payload.career_priorities is not None
            else list(existing.career_priorities or [])
        ),
        include_ai=payload.include_ai,
    )
    return await generate_learning_roadmap(
        session,
        user_id=user_id,
        payload=gen_request,
        settings=settings,
        version=int(existing.version or 1) + 1,
        archive_existing=True,
    )
