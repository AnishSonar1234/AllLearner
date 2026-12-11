"""Job recommendation scoring."""

from __future__ import annotations

from app.data.jobs_catalog import JOBS
from app.data.skills_catalog import canonicalize_skills

DISCLAIMER = (
    "Curated sample roles for practice and planning. Match scores are based on your "
    "skills and are not live hiring decisions."
)


def _label(score: int) -> str:
    if score >= 75:
        return "Strong match"
    if score >= 50:
        return "Good match"
    if score >= 25:
        return "Stretch role"
    return "Explore"


def recommend_jobs(
    user_skills: list[str] | None,
    *,
    search: str | None = None,
    level: str | None = None,
    remote_only: bool = False,
    limit: int = 20,
) -> dict:
    skills = canonicalize_skills(user_skills)
    skill_lookup = {skill.lower() for skill in skills}
    search_term = (search or "").strip().lower()

    results: list[dict] = []
    for job in JOBS:
        if level and job["level"] != level:
            continue
        if remote_only and not job["remote"]:
            continue
        if search_term:
            haystack = " ".join(
                [
                    job["title"],
                    job["company"],
                    job["description"],
                    job["category"],
                    *job["required_skills"],
                    *job["preferred_skills"],
                ]
            ).lower()
            if search_term not in haystack:
                continue

        required = job["required_skills"]
        preferred = job["preferred_skills"]
        matched_required = [skill for skill in required if skill.lower() in skill_lookup]
        matched_preferred = [skill for skill in preferred if skill.lower() in skill_lookup]

        if required:
            score = (len(matched_required) / len(required)) * 75
        else:
            score = 50
        if preferred:
            score += (len(matched_preferred) / len(preferred)) * 20
        if matched_required:
            score += 5

        match_score = max(0, min(100, round(score)))
        matched = matched_required + matched_preferred
        missing = [skill for skill in required + preferred if skill.lower() not in skill_lookup]

        results.append(
            {
                **job,
                "match_score": match_score,
                "match_label": _label(match_score),
                "matched_skills": matched,
                "missing_skills": missing,
            }
        )

    results.sort(key=lambda item: (-item["match_score"], item["posted_days_ago"]))
    limited = results[: max(1, min(limit, 50))]
    return {
        "jobs": limited,
        "total": len(results),
        "profile_skills": skills,
        "disclaimer": DISCLAIMER,
    }
