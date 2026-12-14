"""AI Career Assistant with grounded resume/JD context and clean Markdown output."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Literal
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.metrics import metrics
from app.data.skills_catalog import canonicalize_skills
from app.db.models import Profile, Resume
from app.schemas.assistant import AssistantChatRequest, AssistantContext
from app.services.groq_service import GroqService, GroqServiceError
from app.services.job_matching_service import _extract_experience_years
from app.services.job_providers import extract_skills_from_text
from app.services.resume_service import ACTION_VERBS, _detect_skills, analyze_resume
from app.services.skill_service import target_skills_for_role

logger = logging.getLogger(__name__)

DISCLAIMER = (
    "Guidance is based strictly on your provided profile, resume, and job context. "
    "It does not guarantee ATS score changes, interviews, or hiring outcomes."
)

SUGGESTED_PROMPTS = [
    "Explain my ATS score and how to improve my resume",
    "Review my project descriptions against my target role",
    "Compare my resume to the pasted job description",
    "How should I prepare for interviews?",
]

SYSTEM_PROMPT = """You are AI Career Compass, a senior technical resume reviewer and pragmatic career coach.

Strict grounding rules:
- Base your feedback ONLY on the candidate's uploaded resume, profile, ATS breakdown, and job description provided in the context.
- Never assume or invent work experience, certifications, metrics, numbers, or achievements not present in the context.
- Never list a skill already present in "Resume detected skills" as a missing skill.
- Clearly distinguish between:
  1. Missing skills (skills requested by the target role/JD that are absent from the resume), and
  2. Missing evidence (skills listed without project/experience proof, or project bullets lacking technical specifics or measurable context).
- Explain why the resume received its current ATS score using the factual score factors provided. Never guarantee an ATS score increase or invent projected percentage gains.
- Tailor advice strictly to the candidate's experience level:
  - For freshers/students/entry-level candidates, focus on academic/personal projects, internships, coursework, GitHub/portfolio proof, and core technical skills. Do NOT suggest trimming >5 years of history or claiming senior-level architecture/management ownership.
  - For mid/senior candidates, focus on system ownership, technical trade-offs, leadership scope, and impact clarity.

Formatting rules:
- Format responses in clean Markdown using concise `##` section headings and `- ` bullet points.
- Whenever the user asks for a table, comparison table, matrix, or tabular schedule, create a clean GitHub-Flavored Markdown table (header row, `| --- | --- |` separator row, and concise rows) grounded strictly in the provided context.
- Keep bullets and table cells specific, actionable, and concise (max ~280 words unless a detailed review is requested).
- Do not use emojis, decorative symbols, or excessive bold formatting.
- Avoid repeating the same advice across multiple sections."""

_EMOJI_RE = re.compile(
    "["
    "\U0001f300-\U0001f9ff"
    "\U0001fa00-\U0001faff"
    "\u2600-\u27bf"
    "]+",
    flags=re.UNICODE,
)
_EXCESS_BOLD_RE = re.compile(r"\*\*([^*]{45,})\*\*")


@dataclass(slots=True)
class AssistantSnapshot:
    target_role: str = ""
    profile_skills: list[str] = field(default_factory=list)
    headline: str = ""
    bio: str = ""
    resume_filename: str | None = None
    resume_text: str = ""
    ats_score: int | None = None
    ats_grade: str = ""
    resume_summary: str = ""
    present_sections: list[str] = field(default_factory=list)
    missing_sections: list[str] = field(default_factory=list)
    detected_skills: list[str] = field(default_factory=list)
    skills_with_evidence: list[str] = field(default_factory=list)
    skills_lacking_evidence: list[str] = field(default_factory=list)
    project_snippets: list[str] = field(default_factory=list)
    experience_level: Literal["fresher", "mid", "senior"] = "fresher"
    experience_years: float | None = None
    word_count: int = 0
    has_email: bool = False
    has_phone: bool = False
    has_links: bool = False
    action_verb_count: int = 0
    quantified_count: int = 0
    job_title: str = ""
    job_description: str = ""
    jd_matched_skills: list[str] = field(default_factory=list)
    jd_missing_skills: list[str] = field(default_factory=list)
    jd_missing_evidence: list[str] = field(default_factory=list)


def _infer_experience_tier(
    resume_text: str,
    headline: str,
    target_role: str,
    bio: str,
) -> tuple[Literal["fresher", "mid", "senior"], float | None]:
    combined = "\n".join(part for part in (headline, bio, resume_text) if part)
    lower = combined.lower()
    years = _extract_experience_years(resume_text, headline)

    fresher_markers = (
        "fresher",
        "fresh graduate",
        "recent graduate",
        "undergraduate",
        "student",
        "pursuing",
        "b.tech",
        "b.e.",
        "bachelor of",
        "coursework",
        "academic project",
        "internship",
        "intern ",
    )
    has_fresher_marker = any(marker in lower for marker in fresher_markers)

    if years is not None:
        if years >= 5.0 and not has_fresher_marker:
            return "senior", years
        if years >= 2.0 and not (has_fresher_marker and years <= 2.0):
            return "mid", years
        if years <= 1.5:
            return "fresher", years

    if has_fresher_marker:
        return "fresher", years

    role_hint = f"{headline} {target_role}".lower()
    if any(word in role_hint for word in ("senior", "staff", "principal", "lead")):
        return "senior", years
    if any(word in role_hint for word in ("junior", "entry", "intern", "graduate", "fresher")):
        return "fresher", years
    return "fresher" if not resume_text.strip() else "mid", years


def _extract_project_lines(resume_text: str) -> list[str]:
    if not resume_text.strip():
        return []

    # Try splitting on newlines first; extracted PDF/DOCX text may be single-line.
    raw_lines = [line.strip(" -•*\t") for line in resume_text.splitlines() if line.strip()]
    if len(raw_lines) <= 2:
        raw_lines = [
            seg.strip(" -•*\t")
            for seg in re.split(r"(?<=[.!?])\s+|\s+[•\-]\s+", resume_text)
            if len(seg.strip()) >= 20
        ]

    project_hits: list[str] = []
    keywords = (
        "project",
        "built",
        "developed",
        "designed",
        "implemented",
        "created",
        "architected",
        "deployed",
        "app",
        "api",
        "platform",
        "dashboard",
    )
    for line in raw_lines:
        lower = line.lower()
        if len(line) < 20 or len(line) > 220:
            continue
        if any(word in lower for word in keywords):
            project_hits.append(line)
        if len(project_hits) >= 4:
            break
    return project_hits


def _split_evidence_skills(resume_text: str, detected_skills: list[str]) -> tuple[list[str], list[str]]:
    if not resume_text.strip() or not detected_skills:
        return [], []

    # Remove the dedicated "Skills: ..." segment when checking if a skill has narrative proof
    body_without_skill_list = re.sub(
        r"(?:technical\s+)?skills\s*[:\-].{0,260}",
        " ",
        resume_text,
        flags=re.IGNORECASE,
    ).lower()

    with_evidence: list[str] = []
    lacking_evidence: list[str] = []
    for skill in detected_skills:
        pattern = rf"(?<![a-z0-9]){re.escape(skill.lower())}(?![a-z0-9])"
        if re.search(pattern, body_without_skill_list):
            with_evidence.append(skill)
        else:
            lacking_evidence.append(skill)
    return with_evidence, lacking_evidence


def build_snapshot_from_inputs(
    context: AssistantContext,
    *,
    profile: Profile | None = None,
    resume: Resume | None = None,
) -> AssistantSnapshot:
    target_role = (context.target_role or (profile.target_role if profile else "") or "").strip()
    headline = (profile.headline if profile else "") or ""
    bio = (profile.bio if profile else "") or ""
    profile_skills = canonicalize_skills(
        context.skills or (list(profile.skills or []) if profile else [])
    )

    resume_text = ""
    resume_filename: str | None = None
    ats_score: int | None = context.recent_resume_score
    analysis: dict[str, Any] = {}

    if resume is not None:
        resume_filename = resume.filename
        resume_text = resume.extracted_text or ""
        ats_score = resume.ats_score
        if isinstance(resume.analysis, dict):
            analysis = resume.analysis
    elif context.resume_text and context.resume_text.strip():
        resume_text = context.resume_text.strip()
        analysis = analyze_resume(
            resume_text,
            target_role=target_role or None,
            target_skills=profile_skills or None,
        )
        ats_score = int(analysis.get("ats_score", 0))
        resume_filename = "Provided resume text"

    sections_raw = analysis.get("sections") or []
    present_sections = [s["name"] for s in sections_raw if isinstance(s, dict) and s.get("present")]
    missing_sections = [s["name"] for s in sections_raw if isinstance(s, dict) and not s.get("present")]

    skills_block = analysis.get("skills") or {}
    if isinstance(skills_block, dict) and skills_block.get("detected"):
        detected_skills = canonicalize_skills([str(s) for s in skills_block["detected"]])
    elif resume_text:
        detected_skills = _detect_skills(resume_text)
    else:
        detected_skills = []

    stats = analysis.get("stats") or {}
    lowered_resume = resume_text.lower()
    word_count = int(stats.get("word_count") or (len(resume_text.split()) if resume_text else 0))
    has_email = bool(stats.get("has_email", False))
    has_phone = bool(stats.get("has_phone", False))
    has_links = bool(stats.get("has_links", False))
    action_verb_count = (
        sum(1 for verb in ACTION_VERBS if re.search(rf"\b{verb}\b", lowered_resume))
        if resume_text
        else 0
    )
    quantified_count = (
        len(re.findall(r"(\d+%|\$\s?\d|\b\d{2,}\b)", resume_text))
        if resume_text
        else 0
    )

    exp_level, exp_years = _infer_experience_tier(resume_text, headline, target_role, bio)
    with_ev, lacking_ev = _split_evidence_skills(resume_text, detected_skills)
    projects = _extract_project_lines(resume_text)

    job_title = (context.job_title or "").strip()
    job_description = (context.job_description or "").strip()

    # Determine target skills strictly from JD if provided, otherwise from target_role catalog.
    target_skills: list[str] = []
    if job_description or job_title:
        target_skills = extract_skills_from_text(f"{job_title}\n{job_description}")
    elif target_role:
        target_skills = target_skills_for_role(target_role)

    detected_lookup = {s.lower() for s in detected_skills}
    profile_lookup = {s.lower() for s in profile_skills}
    evidenced_lookup = {s.lower() for s in with_ev}

    jd_matched: list[str] = []
    jd_missing_evidence: list[str] = []
    jd_missing_skills: list[str] = []
    for skill in target_skills:
        low = skill.lower()
        if low in detected_lookup:
            jd_matched.append(skill)
            if resume_text and low not in evidenced_lookup and skill not in jd_missing_evidence:
                jd_missing_evidence.append(skill)
        elif low in profile_lookup:
            # Known on user's profile, but not demonstrated in the uploaded resume
            jd_missing_evidence.append(skill)
        else:
            jd_missing_skills.append(skill)

    # Also include skills listed only in Skills section as lacking narrative evidence
    for skill in lacking_ev:
        if skill not in jd_missing_evidence:
            jd_missing_evidence.append(skill)

    return AssistantSnapshot(
        target_role=target_role,
        profile_skills=profile_skills,
        headline=headline,
        bio=bio,
        resume_filename=resume_filename,
        resume_text=resume_text,
        ats_score=ats_score,
        ats_grade=str(analysis.get("grade") or ""),
        resume_summary=str(analysis.get("summary") or ""),
        present_sections=present_sections,
        missing_sections=missing_sections,
        detected_skills=detected_skills,
        skills_with_evidence=with_ev,
        skills_lacking_evidence=lacking_ev,
        project_snippets=projects,
        experience_level=exp_level,
        experience_years=exp_years,
        word_count=word_count,
        has_email=has_email,
        has_phone=has_phone,
        has_links=has_links,
        action_verb_count=action_verb_count,
        quantified_count=quantified_count,
        job_title=job_title,
        job_description=job_description,
        jd_matched_skills=jd_matched,
        jd_missing_skills=jd_missing_skills,
        jd_missing_evidence=jd_missing_evidence[:8],
    )


async def load_assistant_snapshot(
    session: AsyncSession | None,
    *,
    user_id: UUID,
    context: AssistantContext,
) -> AssistantSnapshot:
    profile: Profile | None = None
    resume: Resume | None = None

    if session is not None:
        profile = await session.get(Profile, user_id)
        if context.resume_id:
            try:
                parsed_id = UUID(context.resume_id)
                resume = (
                    await session.execute(
                        select(Resume).where(Resume.id == parsed_id, Resume.user_id == user_id)
                    )
                ).scalar_one_or_none()
            except ValueError:
                resume = None
        if resume is None and not context.resume_text:
            resume = (
                await session.execute(
                    select(Resume)
                    .where(Resume.user_id == user_id)
                    .order_by(Resume.created_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()

    return build_snapshot_from_inputs(context, profile=profile, resume=resume)


def _format_context_block(snapshot: AssistantSnapshot) -> str:
    lines: list[str] = []
    if snapshot.target_role:
        lines.append(f"Target role: {snapshot.target_role}")
    lines.append(
        f"Inferred experience level: {snapshot.experience_level}"
        + (f" ({snapshot.experience_years:g} years)" if snapshot.experience_years is not None else "")
    )
    if snapshot.headline:
        lines.append(f"Profile headline: {snapshot.headline}")
    if snapshot.profile_skills:
        lines.append(f"Profile skills: {', '.join(snapshot.profile_skills[:20])}")

    if snapshot.ats_score is not None:
        grade_part = f" ({snapshot.ats_grade})" if snapshot.ats_grade else ""
        lines.append(f"Latest resume ATS score: {snapshot.ats_score}/100{grade_part}")
    if snapshot.resume_filename:
        lines.append(f"Resume file: {snapshot.resume_filename}")

    if snapshot.resume_text:
        lines.append(f"Resume word count: {snapshot.word_count}")
        lines.append(
            f"Resume sections present: {', '.join(snapshot.present_sections) or 'None detected'}"
        )
        if snapshot.missing_sections:
            lines.append(f"Resume sections missing: {', '.join(snapshot.missing_sections)}")
        lines.append(
            f"Resume detected skills (DO NOT report these as missing): "
            f"{', '.join(snapshot.detected_skills) or 'None detected'}"
        )
        if snapshot.skills_lacking_evidence:
            lines.append(
                f"Skills listed without project/experience narrative evidence: "
                f"{', '.join(snapshot.skills_lacking_evidence[:10])}"
            )
        lines.append(
            f"Resume signals: email={'yes' if snapshot.has_email else 'no'}, "
            f"phone={'yes' if snapshot.has_phone else 'no'}, "
            f"links={'yes' if snapshot.has_links else 'no'}, "
            f"action_verbs={snapshot.action_verb_count}, "
            f"quantified_details={snapshot.quantified_count}"
        )
        if snapshot.project_snippets:
            lines.append("Extracted project/experience lines:\n- " + "\n- ".join(snapshot.project_snippets))
        lines.append(f"Resume text excerpt:\n{snapshot.resume_text[:4500]}")

    if snapshot.job_title or snapshot.job_description:
        if snapshot.job_title:
            lines.append(f"Target job title: {snapshot.job_title}")
        if snapshot.job_description:
            lines.append(f"Provided job description:\n{snapshot.job_description[:2500]}")
    if snapshot.jd_matched_skills:
        lines.append(f"Matched target skills: {', '.join(snapshot.jd_matched_skills)}")
    if snapshot.jd_missing_skills:
        lines.append(f"Missing target skills (not in resume or profile): {', '.join(snapshot.jd_missing_skills)}")
    if snapshot.jd_missing_evidence:
        lines.append(f"Skills needing stronger project/work evidence: {', '.join(snapshot.jd_missing_evidence)}")

    return "\n".join(lines) if lines else "No profile or resume context provided yet."


def _postprocess_reply(text: str) -> str:
    cleaned = _EMOJI_RE.sub("", text)
    cleaned = _EXCESS_BOLD_RE.sub(r"\1", cleaned)
    cleaned = re.sub(r"(?m)^\s*[•*]\s+", "- ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _build_ats_breakdown_bullets(snapshot: AssistantSnapshot) -> list[str]:
    bullets: list[str] = []
    if snapshot.resume_text:
        bullets.append(
            f"Structure: {len(snapshot.present_sections)}/6 standard sections found"
            + (f" (missing: {', '.join(snapshot.missing_sections[:3])})." if snapshot.missing_sections else ".")
        )
        bullets.append(
            f"Keyword coverage: {len(snapshot.detected_skills)} recognized technical/domain skills detected"
            + (f" ({', '.join(snapshot.detected_skills[:6])})." if snapshot.detected_skills else ".")
        )
        contact_missing = []
        if not snapshot.has_email:
            contact_missing.append("email")
        if not snapshot.has_phone:
            contact_missing.append("phone")
        if not snapshot.has_links:
            contact_missing.append("GitHub/LinkedIn/portfolio link")
        bullets.append(
            "Contact and links: "
            + ("all key contact fields and profile links detected." if not contact_missing else f"missing {', '.join(contact_missing)}.")
        )
        bullets.append(
            f"Writing evidence: {snapshot.action_verb_count} action verbs and {snapshot.quantified_count} quantified details across {snapshot.word_count} words."
        )
    elif snapshot.ats_score is not None:
        bullets.append(
            f"Recorded ATS score: {snapshot.ats_score}/100. Upload or select a parsed resume to inspect exact section and keyword details."
        )
    else:
        bullets.append("No parsed resume text is attached yet; upload a resume in Resume Analyzer for a section-by-section breakdown.")
    return bullets


def _guided_resume_review(snapshot: AssistantSnapshot) -> str:
    role = snapshot.job_title or snapshot.target_role or "your target role"
    exp_label = {
        "fresher": "entry-level / fresher",
        "mid": "mid-level",
        "senior": "senior-level",
    }[snapshot.experience_level]

    score_header = (
        f"Your resume scored {snapshot.ats_score}/100"
        + (f" ({snapshot.ats_grade})" if snapshot.ats_grade else "")
        if snapshot.ats_score is not None
        else "No ATS score is recorded yet"
    )

    lines: list[str] = [
        "## ATS Score Overview",
        f"- {score_header} for {role} ({exp_label} profile).",
        *[f"- {b}" for b in _build_ats_breakdown_bullets(snapshot)],
        "",
        "## Demonstrated Strengths",
    ]

    if snapshot.jd_matched_skills:
        lines.append(f"- Already demonstrated for {role}: {', '.join(snapshot.jd_matched_skills[:8])}.")
    elif snapshot.detected_skills:
        lines.append(f"- Verified skills in your resume: {', '.join(snapshot.detected_skills[:8])}.")
    elif snapshot.profile_skills:
        lines.append(f"- Skills listed on your profile: {', '.join(snapshot.profile_skills[:8])}.")
    else:
        lines.append("- Add a clear Skills section so relevant technical tools are recognized.")

    if snapshot.skills_with_evidence:
        lines.append(
            f"- Supported by project or experience descriptions: {', '.join(snapshot.skills_with_evidence[:6])}."
        )

    lines.extend(["", "## Missing Skills vs. Missing Evidence"])
    if snapshot.jd_missing_skills:
        lines.append(
            f"- Missing skills for {role} (not found in your resume or profile): {', '.join(snapshot.jd_missing_skills[:6])}."
        )
    else:
        lines.append(
            f"- No major missing skills detected against the currently identified requirements for {role}."
        )

    if snapshot.jd_missing_evidence:
        lines.append(
            f"- Missing evidence (listed without concrete project or work proof): {', '.join(snapshot.jd_missing_evidence[:6])}."
        )
    if snapshot.missing_sections:
        lines.append(
            f"- Missing resume sections: {', '.join(snapshot.missing_sections[:4])}."
        )

    lines.extend(["", "## Actionable Improvements"])
    if snapshot.project_snippets:
        sample = snapshot.project_snippets[0][:120].rstrip(".")
        if snapshot.experience_level == "fresher":
            lines.append(
                f"- Expand your existing entry (\"{sample}...\") by stating your exact technical contribution, tools used, and observed outcome without inventing metrics."
            )
        else:
            lines.append(
                f"- Strengthen your existing bullet (\"{sample}...\") by clarifying system scope, your direct ownership, and verified results."
            )
    elif snapshot.experience_level == "fresher":
        lines.append(
            "- Add 2-3 academic or personal projects with clear bullet points describing what you built, which technologies you used, and how you tested or deployed them."
        )
    else:
        lines.append(
            "- Structure each role with concise bullets showing the problem solved, architecture or tools used, and measurable operational impact."
        )

    if snapshot.experience_level == "fresher":
        lines.append(
            "- Keep focus on hands-on projects, internships, relevant coursework, and a public GitHub or portfolio link rather than senior management claims."
        )
    else:
        lines.append(
            "- Align your top summary and recent experience bullets with the core technical requirements of the target role."
        )

    if not snapshot.has_links and snapshot.resume_text:
        lines.append("- Add clickable GitHub, LinkedIn, or portfolio links in your header.")
    if snapshot.quantified_count < 3 and snapshot.resume_text:
        lines.append(
            "- Where accurate data exists (such as dataset size, test count, or user count), include factual numbers instead of vague descriptions."
        )

    return _postprocess_reply("\n".join(lines))


def _guided_table_reply(message: str, snap: AssistantSnapshot) -> str:
    role = snap.job_title or snap.target_role or "your target role"
    text = message.lower()

    if re.search(r"(ats|score|section|factor|breakdown)", text) and (
        snap.resume_text or snap.ats_score is not None
    ):
        score_text = f"{snap.ats_score}/100" if snap.ats_score is not None else "Not scored"
        sections_val = (
            f"{len(snap.present_sections)}/6 present"
            if snap.resume_text
            else "Not parsed"
        )
        missing_sec = ", ".join(snap.missing_sections[:3]) if snap.missing_sections else "None"
        skills_val = f"{len(snap.detected_skills)} detected"
        links_val = "Present" if snap.has_links else "Missing GitHub/LinkedIn/portfolio link"
        contact_val = (
            "Email & phone found"
            if (snap.has_email and snap.has_phone)
            else "Missing email or phone"
        )
        lines = [
            f"## ATS Score Breakdown ({score_text})",
            "",
            "| Factor | Current Status | Grounded Action |",
            "| --- | --- | --- |",
            f"| Sections | {sections_val} | Add missing sections: {missing_sec} |",
            f"| Recognized Skills | {skills_val} | Include exact skills from target roles where accurate |",
            f"| Contact Info | {contact_val} | Keep email and phone clearly at the top |",
            f"| Online Links | {links_val} | Add a verifiable GitHub, LinkedIn, or portfolio URL |",
            f"| Action & Evidence | {snap.action_verb_count} verbs, {snap.quantified_count} numbers | Use concrete verbs and factual project scope across {snap.word_count} words |",
        ]
        return _postprocess_reply("\n".join(lines))

    if re.search(r"(plan|schedule|week|roadmap|prep|interview)", text):
        focus_skills = snap.jd_missing_skills[:3] or snap.jd_missing_evidence[:3] or ["Core role skills"]
        primary_skill = focus_skills[0]
        secondary_skill = focus_skills[1] if len(focus_skills) > 1 else "Testing & documentation"
        project_focus = (
            f"Refine existing entry ({snap.project_snippets[0][:65]}...)"
            if snap.project_snippets
            else f"Build one focused project demonstrating {primary_skill}"
        )
        stage_label = "Academic / Personal Projects" if snap.experience_level == "fresher" else "Role Ownership & Impact"
        lines = [
            f"## Action Plan for {role}",
            "",
            "| Phase | Focus Area | Concrete Action |",
            "| --- | --- | --- |",
            f"| Week 1 | {stage_label} | {project_focus} |",
            f"| Week 2 | Skill Gap ({primary_skill}) | Practice {primary_skill} in a small, verifiable build |",
            f"| Week 3 | Depth ({secondary_skill}) | Add tests, README notes, and connect {secondary_skill} to your resume |",
            f"| Week 4 | Applications & Interviews | Apply to matched {role} openings and rehearse 2 project walkthroughs |",
        ]
        return _postprocess_reply("\n".join(lines))

    # Default grounded resume / skill comparison table
    rows: list[str] = []
    for skill in snap.jd_matched_skills[:5]:
        status = (
            "Missing evidence"
            if skill in snap.jd_missing_evidence
            else "Demonstrated in resume"
        )
        note = (
            "Listed in skills; add concrete project or work proof"
            if skill in snap.jd_missing_evidence
            else "Already supported in resume content"
        )
        rows.append(f"| {skill} | {status} | {note} |")

    for skill in snap.jd_missing_skills[:5]:
        rows.append(
            f"| {skill} | Missing skill | Absent from resume; learn or build a project if targeting {role} |"
        )

    if not rows:
        for skill in (snap.detected_skills or snap.profile_skills)[:6]:
            has_ev = skill in snap.skills_with_evidence
            rows.append(
                f"| {skill} | {'Demonstrated' if has_ev else 'Missing evidence'} | "
                f"{'Supported by resume text' if has_ev else 'Add a project or experience bullet showing usage'} |"
            )

    if not rows:
        rows.append(
            f"| Resume Context | No resume uploaded | Upload a resume in Resume Analyzer for a skill-by-skill table for {role} |"
        )

    lines = [
        f"## Resume & Skill Comparison for {role}",
        "",
        "| Skill / Area | Status | Evidence & Next Step |",
        "| --- | --- | --- |",
        *rows,
    ]
    return _postprocess_reply("\n".join(lines))


def _guided_reply(
    message: str,
    context: AssistantContext,
    snapshot: AssistantSnapshot | None = None,
) -> str:
    snap = snapshot or build_snapshot_from_inputs(context)
    text = message.lower()
    role = snap.job_title or snap.target_role or "your target role"
    skills = (
        ", ".join((snap.detected_skills or snap.profile_skills)[:6])
        or "your current skills"
    )

    if re.search(r"\b(table|tabular|columns?|matrix|grid)\b", text):
        return _guided_table_reply(message, snap)

    if re.search(r"\b(hi|hello|hey|start|help)\b", text) and len(text.split()) <= 6:
        return _postprocess_reply(
            f"## Career Compass\n"
            f"- Current focus: {role} ({snap.experience_level} level).\n"
            + (f"- Latest resume ATS score: {snap.ats_score}/100.\n" if snap.ats_score is not None else "")
            + "- Ask me to explain your ATS score, review your projects against a job description, prioritize missing skills, or prepare for interviews."
        )

    if re.search(r"(resume|cv|ats|score|project|bullet|job description|jd|tailor|review)", text):
        return _guided_resume_review(snap)

    if re.search(r"(skill|learn|gap|course|study|roadmap)", text):
        gap_line = (
            f"- Highest-priority missing skills for {role}: {', '.join(snap.jd_missing_skills[:5])}."
            if snap.jd_missing_skills
            else f"- Core skills you already cover for {role}: {skills}."
        )
        evidence_line = (
            f"- Skills needing stronger project proof: {', '.join(snap.jd_missing_evidence[:5])}."
            if snap.jd_missing_evidence
            else "- Connect each target skill to one small project with tests and documentation."
        )
        return _postprocess_reply(
            f"## Skill Plan for {role}\n"
            f"{gap_line}\n"
            f"{evidence_line}\n"
            f"- Focus on one missing skill at a time and apply it in a concrete project on your resume."
        )

    if re.search(r"(job|apply|search|hiring|internship|opening)", text):
        focus = (
            "internships, graduate programs, and entry-level roles"
            if snap.experience_level == "fresher"
            else f"{snap.experience_level}-level {role} openings"
        )
        return _postprocess_reply(
            f"## Job Search Plan for {role}\n"
            f"- Target {focus} that align with your verified skills ({skills}).\n"
            "- Tailor your summary and project order to mirror the job description without adding unverified claims.\n"
            "- Track applications, interview dates, and follow-up notes in Job Finder & Tracker."
        )

    if re.search(r"(interview|star|behavioral|technical round)", text):
        project_tip = (
            f"- Prepare a 3-minute walkthrough of your work ({snap.project_snippets[0][:90]}...)."
            if snap.project_snippets
            else f"- Prepare 2 project deep-dives demonstrating {skills}."
        )
        return _postprocess_reply(
            f"## Interview preparation for {role}\n"
            f"- Build concise STAR examples covering problem-solving, collaboration, setbacks, and learning.\n"
            f"{project_tip}\n"
            "- Practice explaining design choices, trade-offs, and debugging steps clearly out loud."
        )

    return _guided_resume_review(snap) if snap.resume_text or snap.ats_score is not None else _postprocess_reply(
        f"## Next Steps for {role}\n"
        f"- Verified base skills: {skills}.\n"
        "- Upload your resume in Resume Analyzer and paste a target job description for an evidence-based review.\n"
        "- Use Skill Gaps and Job Matches to prioritize missing skills and track applications."
    )


def _build_messages(
    request: AssistantChatRequest,
    snapshot: AssistantSnapshot,
) -> list[dict[str, str]]:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.append(
        {
            "role": "system",
            "content": "Grounded candidate and job context:\n" + _format_context_block(snapshot),
        }
    )
    for item in request.history[-10:]:
        messages.append({"role": item.role, "content": item.content})
    messages.append({"role": "user", "content": request.message})
    return messages


async def _llm_reply(
    request: AssistantChatRequest,
    settings: Settings,
    snapshot: AssistantSnapshot,
) -> str | None:
    if not settings.groq_api_key:
        return None

    messages = _build_messages(request, snapshot)
    groq = GroqService(settings, client_factory=httpx.AsyncClient)

    try:
        raw = await groq.chat_completion(
            messages,
            temperature=0.25,
            max_tokens=850,
            timeout=30.0,
        )
        return _postprocess_reply(raw)
    except (GroqServiceError, Exception):  # noqa: BLE001 - never break chat because a provider is down
        logger.exception("LLM assistant call failed; falling back to guided mode")

    return None


async def get_assistant_reply(
    request: AssistantChatRequest,
    settings: Settings,
    *,
    snapshot: AssistantSnapshot | None = None,
) -> dict:
    resolved = snapshot or build_snapshot_from_inputs(request.context)
    reply = await _llm_reply(request, settings, resolved)
    mode = "ai" if reply else "guided"
    if not reply:
        reply = _guided_reply(request.message, request.context, resolved)
    metrics.record_assistant_reply(mode)

    return {
        "reply": reply,
        "mode": mode,
        "suggested_prompts": SUGGESTED_PROMPTS,
        "disclaimer": DISCLAIMER,
    }


def _format_sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


def _chunk_text(text: str, words_per_chunk: int = 4) -> list[str]:
    tokens = re.findall(r"\S+\s*", text)
    if not tokens:
        return [text] if text else []
    return [
        "".join(tokens[index : index + words_per_chunk])
        for index in range(0, len(tokens), words_per_chunk)
    ]


async def stream_assistant_reply(
    request: AssistantChatRequest,
    settings: Settings,
    *,
    snapshot: AssistantSnapshot | None = None,
) -> AsyncIterator[str]:
    """Yield SSE events (`meta`, `delta`, `done`) for the career assistant."""
    resolved = snapshot or build_snapshot_from_inputs(request.context)
    if settings.groq_api_key:
        messages = _build_messages(request, resolved)
        groq = GroqService(settings, client_factory=httpx.AsyncClient)
        emitted_any = False
        chunks: list[str] = []
        try:
            async for delta in groq.stream_chat_completion(
                messages,
                temperature=0.25,
                max_tokens=850,
                timeout=60.0,
            ):
                if not emitted_any:
                    emitted_any = True
                    yield _format_sse(
                        "meta",
                        {
                            "mode": "ai",
                            "suggested_prompts": SUGGESTED_PROMPTS,
                            "disclaimer": DISCLAIMER,
                        },
                    )
                chunks.append(delta)
                yield _format_sse("delta", {"delta": delta})
        except Exception:  # noqa: BLE001 - fall back to guided mode if upstream fails
            logger.exception("Streaming LLM assistant call failed; falling back to guided mode")

        if emitted_any:
            full_reply = _postprocess_reply("".join(chunks))
            metrics.record_assistant_reply("ai")
            yield _format_sse(
                "done",
                {
                    "reply": full_reply,
                    "mode": "ai",
                    "suggested_prompts": SUGGESTED_PROMPTS,
                    "disclaimer": DISCLAIMER,
                },
            )
            return

    guided = _guided_reply(request.message, request.context, resolved)
    metrics.record_assistant_reply("guided")
    yield _format_sse(
        "meta",
        {
            "mode": "guided",
            "suggested_prompts": SUGGESTED_PROMPTS,
            "disclaimer": DISCLAIMER,
        },
    )
    for chunk in _chunk_text(guided):
        yield _format_sse("delta", {"delta": chunk})
        await asyncio.sleep(0)
    yield _format_sse(
        "done",
        {
            "reply": guided,
            "mode": "guided",
            "suggested_prompts": SUGGESTED_PROMPTS,
            "disclaimer": DISCLAIMER,
        },
    )
