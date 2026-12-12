"""Job recommendation scoring and optional live remote feed."""

from __future__ import annotations

import html
import logging
import re
import time
from datetime import UTC, datetime

import httpx

from app.core.config import Settings
from app.data.jobs_catalog import JOBS
from app.data.skills_catalog import SKILL_ALIASES, SKILL_RESOURCES, canonicalize_skills

logger = logging.getLogger(__name__)

DISCLAIMER = (
    "Curated sample roles for practice and planning. Match scores are based on your "
    "skills and are not live hiring decisions."
)

LIVE_DISCLAIMER = (
    "Live remote roles fetched from the configured job feed and ranked against your "
    "skills. Verify details directly on the employer's posting."
)

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_LIVE_CACHE: dict[str, tuple[float, list[dict]]] = {}


def _label(score: int) -> str:
    if score >= 75:
        return "Strong match"
    if score >= 50:
        return "Good match"
    if score >= 25:
        return "Stretch role"
    return "Explore"


def _strip_html(raw: str) -> str:
    unescaped = html.unescape(raw or "")
    stripped = _HTML_TAG_RE.sub(" ", unescaped)
    return _WHITESPACE_RE.sub(" ", stripped).strip()


def _infer_level(title: str) -> str:
    lower = title.lower()
    if any(word in lower for word in ("senior", "staff", "principal", "lead", "head")):
        return "senior"
    if any(word in lower for word in ("junior", "entry", "intern", "graduate", "associate")):
        return "entry"
    return "mid"


def _extract_skills(text: str, tags: list[str] | None = None) -> list[str]:
    candidates: list[str] = list(tags or [])
    lower_text = f" {text.lower()} "
    for alias, canonical in SKILL_ALIASES.items():
        if re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", lower_text):
            candidates.append(canonical)
    for skill in SKILL_RESOURCES:
        if re.search(rf"(?<![a-z0-9]){re.escape(skill.lower())}(?![a-z0-9])", lower_text):
            candidates.append(skill)
    return canonicalize_skills(candidates)[:10]


def _days_since(iso_str: str | None) -> int:
    if not iso_str:
        return 1
    try:
        parsed = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        return max(0, (datetime.now(UTC) - parsed).days)
    except ValueError:
        return 1


def _normalize_live_job(item: dict) -> dict | None:
    title = str(item.get("title") or "").strip()
    company = str(item.get("company_name") or item.get("company") or "").strip()
    if not title or not company:
        return None
    description = _strip_html(str(item.get("description") or ""))[:420]
    tags = [str(tag) for tag in (item.get("tags") or []) if isinstance(tag, str)]
    skills = _extract_skills(f"{title} {description}", tags)
    required = skills[:4]
    preferred = skills[4:8]
    raw_type = str(item.get("job_type") or "Full-time").replace("_", " ").strip()
    employment_type = raw_type.title() if raw_type else "Full-time"
    location = str(item.get("candidate_required_location") or item.get("location") or "Remote").strip()
    return {
        "id": f"live-{item.get('id', abs(hash((title, company))))}",
        "title": title,
        "company": company,
        "location": location or "Remote",
        "remote": True,
        "level": _infer_level(title),
        "employment_type": employment_type,
        "salary_range": str(item.get("salary") or "").strip() or "Not disclosed",
        "category": str(item.get("category") or "Engineering").strip(),
        "description": description or f"{title} at {company}.",
        "required_skills": required,
        "preferred_skills": preferred,
        "posted_days_ago": _days_since(item.get("publication_date")),
        "apply_url": str(item.get("url") or "").strip() or None,
    }


def clear_live_jobs_cache() -> None:
    _LIVE_CACHE.clear()


async def fetch_live_jobs(settings: Settings) -> list[dict]:
    feed_url = settings.live_jobs_feed_url
    if not feed_url:
        return []

    now = time.monotonic()
    cached = _LIVE_CACHE.get(feed_url)
    if cached and (now - cached[0]) < max(0, settings.live_jobs_cache_seconds):
        return cached[1]

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(feed_url, params={"limit": 50})
            response.raise_for_status()
            payload = response.json()
        raw_jobs = payload.get("jobs") if isinstance(payload, dict) else payload
        if not isinstance(raw_jobs, list):
            return []
        normalized = [
            job
            for item in raw_jobs[:50]
            if isinstance(item, dict) and (job := _normalize_live_job(item)) is not None
        ]
        _LIVE_CACHE[feed_url] = (now, normalized)
        return normalized
    except Exception:  # noqa: BLE001 - fall back to curated jobs if feed fails
        logger.warning("Live job feed fetch failed (%s); falling back to curated roles", feed_url)
        return []


def recommend_jobs(
    user_skills: list[str] | None,
    *,
    search: str | None = None,
    level: str | None = None,
    remote_only: bool = False,
    limit: int = 20,
    catalog: list[dict] | None = None,
    source: str = "curated",
) -> dict:
    skills = canonicalize_skills(user_skills)
    skill_lookup = {skill.lower() for skill in skills}
    search_term = (search or "").strip().lower()
    active_catalog = catalog if catalog is not None else JOBS

    results: list[dict] = []
    for job in active_catalog:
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
        "disclaimer": LIVE_DISCLAIMER if source == "live" else DISCLAIMER,
        "source": source,
    }
