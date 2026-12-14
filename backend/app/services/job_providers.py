"""Provider-independent job integration layer and feed normalization."""

from __future__ import annotations

import hashlib
import html
import logging
import re
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.data.jobs_catalog import JOBS
from app.data.skills_catalog import SKILL_ALIASES, SKILL_RESOURCES, canonicalize_skills
from app.db.models import Job

logger = logging.getLogger(__name__)

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_YEARS_RANGE_RE = re.compile(r"(\d{1,2})\s*(?:-|to|–)\s*(\d{1,2})\s*\+?\s*years?", re.IGNORECASE)
_YEARS_SINGLE_RE = re.compile(r"(\d{1,2})\s*\+?\s*years?\s*(?:of\s+)?(?:experience|exp)?", re.IGNORECASE)
_SALARY_NUM_RE = re.compile(r"([€£$]|CA\$|USD|EUR|GBP|CAD)?\s*(\d{2,3}(?:,\d{3})*|\d+(?:\.\d+)?)\s*(k)?", re.IGNORECASE)


WorkMode = Literal["remote", "hybrid", "onsite"]
ExperienceLevel = Literal["entry", "mid", "senior"]


@dataclass(slots=True)
class NormalizedJob:
    source: str
    external_id: str
    title: str
    company: str
    location: str
    work_mode: WorkMode
    remote: bool
    experience_level: ExperienceLevel
    min_experience_years: int | None
    max_experience_years: int | None
    experience_requirements: str
    education_requirement: str
    employment_type: str
    category: str
    salary_range: str
    salary_min: int | None
    salary_max: int | None
    salary_currency: str
    description: str
    responsibilities: list[str] = field(default_factory=list)
    required_skills: list[str] = field(default_factory=list)
    preferred_skills: list[str] = field(default_factory=list)
    apply_url: str | None = None
    posted_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    company_details: dict[str, Any] = field(default_factory=dict)

    def to_legacy_dict(self) -> dict[str, Any]:
        days_ago = max(0, (datetime.now(UTC) - _ensure_utc(self.posted_at)).days)
        return {
            "id": f"{self.source}:{self.external_id}" if self.source != "curated" else self.external_id,
            "external_id": self.external_id,
            "source": self.source,
            "title": self.title,
            "company": self.company,
            "company_details": self.company_details or {"name": self.company},
            "location": self.location,
            "work_mode": self.work_mode,
            "remote": self.remote,
            "level": self.experience_level,
            "experience_level": self.experience_level,
            "min_experience_years": self.min_experience_years,
            "max_experience_years": self.max_experience_years,
            "experience_requirements": self.experience_requirements,
            "education_requirement": self.education_requirement,
            "employment_type": self.employment_type,
            "salary_range": self.salary_range,
            "salary_min": self.salary_min,
            "salary_max": self.salary_max,
            "salary_currency": self.salary_currency,
            "category": self.category,
            "description": self.description,
            "responsibilities": self.responsibilities,
            "required_skills": self.required_skills,
            "preferred_skills": self.preferred_skills,
            "posted_days_ago": days_ago,
            "posted_at": _ensure_utc(self.posted_at),
            "apply_url": self.apply_url,
        }


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def strip_html(raw: str) -> str:
    unescaped = html.unescape(raw or "")
    stripped = _HTML_TAG_RE.sub(" ", unescaped)
    return _WHITESPACE_RE.sub(" ", stripped).strip()


def extract_skills_from_text(text: str, tags: list[str] | None = None) -> list[str]:
    candidates: list[str] = list(tags or [])
    lower_text = f" {text.lower()} "
    for alias, canonical in SKILL_ALIASES.items():
        if re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", lower_text):
            candidates.append(canonical)
    for skill in SKILL_RESOURCES:
        if re.search(rf"(?<![a-z0-9]){re.escape(skill.lower())}(?![a-z0-9])", lower_text):
            candidates.append(skill)
    return canonicalize_skills(candidates)[:12]


def infer_work_mode(
    location: str,
    title: str = "",
    description: str = "",
    remote_flag: bool | None = None,
) -> WorkMode:
    combined = f"{location} {title} {description[:300]}".lower()
    if "hybrid" in combined:
        return "hybrid"
    if remote_flag is True or "remote" in combined or "worldwide" in combined or "anywhere" in combined:
        return "remote"
    if remote_flag is False:
        return "onsite"
    return "onsite"


def infer_experience(title: str, description: str = "") -> tuple[ExperienceLevel, int | None, int | None, str]:
    lower_title = title.lower()
    combined = f"{title} {description[:1500]}"
    min_years: int | None = None
    max_years: int | None = None

    range_match = _YEARS_RANGE_RE.search(combined)
    if range_match:
        min_years = int(range_match.group(1))
        max_years = int(range_match.group(2))
    else:
        single_match = _YEARS_SINGLE_RE.search(combined)
        if single_match:
            years = int(single_match.group(1))
            if 0 <= years <= 20:
                min_years = years

    if any(word in lower_title for word in ("senior", "staff", "principal", "lead", "head", "architect")):
        level: ExperienceLevel = "senior"
        min_years = min_years if min_years is not None else 5
    elif any(word in lower_title for word in ("junior", "entry", "intern", "graduate", "associate", "trainee")):
        level = "entry"
        min_years = min_years if min_years is not None else 0
        max_years = max_years if max_years is not None else 2
    elif min_years is not None and min_years >= 5:
        level = "senior"
    elif min_years is not None and min_years <= 1:
        level = "entry"
    else:
        level = "mid"
        if min_years is None:
            min_years = 2

    if min_years is not None and max_years is not None:
        summary = f"{min_years}-{max_years} years of relevant experience"
    elif min_years is not None:
        summary = f"{min_years}+ years of relevant experience" if min_years > 0 else "Entry-level (0-2 years)"
    else:
        summary = f"{level.title()} level experience"
    return level, min_years, max_years, summary


def infer_education(description: str) -> str:
    lower = description.lower()
    if any(term in lower for term in ("phd", "doctorate")):
        return "PhD or Master's degree in a relevant technical field"
    if any(term in lower for term in ("master's", "masters", "m.s.", "msc")):
        return "Master's or Bachelor's degree in a quantitative/technical field"
    if any(term in lower for term in ("bachelor", "b.s.", "bsc", "computer science", "degree")):
        return "Bachelor's degree or equivalent practical experience"
    return "Relevant skills, portfolio, or equivalent degree experience"


def parse_salary_info(
    salary_str: str | None = None,
    salary_min: int | None = None,
    salary_max: int | None = None,
    currency: str = "USD",
) -> tuple[str, int | None, int | None, str]:
    clean_str = (salary_str or "").strip()
    detected_currency = currency
    if "€" in clean_str or "EUR" in clean_str.upper():
        detected_currency = "EUR"
    elif "£" in clean_str or "GBP" in clean_str.upper():
        detected_currency = "GBP"
    elif "CA$" in clean_str or "CAD" in clean_str.upper():
        detected_currency = "CAD"

    parsed_nums: list[int] = []
    if clean_str and (salary_min is None or salary_max is None):
        for match in _SALARY_NUM_RE.finditer(clean_str):
            raw_val = match.group(2).replace(",", "")
            try:
                num = float(raw_val)
            except ValueError:
                continue
            if match.group(3):
                num *= 1000
            if num >= 10000:
                parsed_nums.append(int(num))
        if parsed_nums:
            salary_min = salary_min or min(parsed_nums)
            salary_max = salary_max or max(parsed_nums)

    if not clean_str:
        if salary_min and salary_max:
            clean_str = f"{detected_currency} {salary_min:,} - {salary_max:,}"
        elif salary_min:
            clean_str = f"From {detected_currency} {salary_min:,}"
        else:
            clean_str = "Not disclosed"
    return clean_str, salary_min, salary_max, detected_currency


def extract_responsibilities(description: str) -> list[str]:
    if not description:
        return []
    sentences = [
        segment.strip(" -•*\t\n")
        for segment in re.split(r"(?<=[.!?])\s+|\n+", description)
        if len(segment.strip()) >= 25
    ]
    return sentences[:5]


def parse_posted_at(raw: str | int | float | None, *, fallback_days_ago: int = 1) -> datetime:
    if isinstance(raw, (int, float)):
        try:
            return datetime.fromtimestamp(float(raw), tz=UTC)
        except (ValueError, OSError):
            pass
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
            return _ensure_utc(parsed)
        except ValueError:
            pass
    return datetime.now(UTC) - timedelta(days=max(0, fallback_days_ago))


def _stable_external_id(source: str, raw_id: Any, title: str, company: str, url: str | None) -> str:
    if raw_id is not None and str(raw_id).strip():
        return str(raw_id).strip()[:180]
    digest = hashlib.sha256(f"{source}|{title.lower()}|{company.lower()}|{url or ''}".encode()).hexdigest()[:24]
    return f"gen-{digest}"


class JobProvider(ABC):
    """Abstract job source adapter returning normalized job postings."""

    source_name: str

    @abstractmethod
    async def fetch_jobs(self, *, query: str | None = None, limit: int = 50) -> list[NormalizedJob]:
        raise NotImplementedError


class CuratedJobProvider(JobProvider):
    source_name = "curated"

    async def fetch_jobs(self, *, query: str | None = None, limit: int = 50) -> list[NormalizedJob]:
        items: list[NormalizedJob] = []
        q = (query or "").strip().lower()
        for entry in JOBS:
            if q and q not in f"{entry['title']} {entry['company']} {entry['description']}".lower():
                continue
            work_mode = entry.get("work_mode") or ("remote" if entry.get("remote") else "onsite")
            posted_days = int(entry.get("posted_days_ago", 1))
            salary_range, salary_min, salary_max, salary_currency = parse_salary_info(
                entry.get("salary_range"),
                entry.get("salary_min"),
                entry.get("salary_max"),
                entry.get("salary_currency", "USD"),
            )
            items.append(
                NormalizedJob(
                    source=self.source_name,
                    external_id=str(entry["id"]),
                    title=entry["title"],
                    company=entry["company"],
                    company_details=entry.get("company_details") or {"name": entry["company"]},
                    location=entry["location"],
                    work_mode=work_mode,
                    remote=work_mode == "remote",
                    experience_level=entry["level"],
                    min_experience_years=entry.get("min_experience_years"),
                    max_experience_years=entry.get("max_experience_years"),
                    experience_requirements=entry.get("experience_requirements") or "",
                    education_requirement=entry.get("education_requirement") or "",
                    employment_type=entry["employment_type"],
                    category=entry.get("category", "Engineering"),
                    salary_range=salary_range,
                    salary_min=salary_min,
                    salary_max=salary_max,
                    salary_currency=salary_currency,
                    description=entry["description"],
                    responsibilities=list(entry.get("responsibilities") or []),
                    required_skills=list(entry.get("required_skills") or []),
                    preferred_skills=list(entry.get("preferred_skills") or []),
                    apply_url=entry.get("apply_url"),
                    posted_at=datetime.now(UTC) - timedelta(days=posted_days),
                )
            )
            if len(items) >= limit:
                break
        return items


def _dedupe_normalized(items: list[NormalizedJob]) -> list[NormalizedJob]:
    seen: set[tuple[str, str]] = set()
    unique: list[NormalizedJob] = []
    for item in items:
        key = (item.source, item.external_id)
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


class RemotiveJobProvider(JobProvider):
    """Approved public JSON feed from Remotive (`LIVE_JOBS_FEED_URL`)."""

    source_name = "live"

    def __init__(
        self,
        feed_url: str,
        *,
        client_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.feed_url = feed_url
        self._client_factory = client_factory or httpx.AsyncClient

    async def fetch_jobs(self, *, query: str | None = None, limit: int = 50) -> list[NormalizedJob]:
        params: dict[str, Any] = {"limit": limit}
        if query:
            params["search"] = query
        async with self._client_factory(timeout=10.0) as client:
            response = await client.get(self.feed_url, params=params)
            response.raise_for_status()
            payload = response.json()

        raw_jobs = payload.get("jobs") if isinstance(payload, dict) else payload
        if not isinstance(raw_jobs, list):
            return []

        results: list[NormalizedJob] = []
        for item in raw_jobs[:limit]:
            if not isinstance(item, dict):
                continue
            normalized = normalize_external_item(item, source=self.source_name, default_remote=True)
            if normalized is not None:
                results.append(normalized)
        return _dedupe_normalized(results)


class ArbeitnowJobProvider(JobProvider):
    """Approved public JSON job board API from Arbeitnow."""

    source_name = "arbeitnow"

    def __init__(
        self,
        feed_url: str,
        *,
        client_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.feed_url = feed_url
        self._client_factory = client_factory or httpx.AsyncClient

    async def fetch_jobs(self, *, query: str | None = None, limit: int = 50) -> list[NormalizedJob]:
        async with self._client_factory(timeout=10.0) as client:
            response = await client.get(self.feed_url)
            response.raise_for_status()
            payload = response.json()

        raw_jobs = payload.get("data") if isinstance(payload, dict) else payload
        if not isinstance(raw_jobs, list):
            return []

        q = (query or "").strip().lower()
        results: list[NormalizedJob] = []
        for item in raw_jobs:
            if not isinstance(item, dict):
                continue
            normalized = normalize_external_item(item, source=self.source_name, default_remote=None)
            if normalized is None:
                continue
            if q and q not in f"{normalized.title} {normalized.company} {normalized.description}".lower():
                continue
            results.append(normalized)
            if len(results) >= limit:
                break
        return results


class AdzunaJobProvider(JobProvider):
    """Approved Adzuna REST API adapter (requires ADZUNA_APP_ID and ADZUNA_APP_KEY)."""

    source_name = "adzuna"

    def __init__(
        self,
        app_id: str,
        app_key: str,
        country: str = "us",
        *,
        client_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.app_id = app_id
        self.app_key = app_key
        self.country = country
        self._client_factory = client_factory or httpx.AsyncClient

    async def fetch_jobs(self, *, query: str | None = None, limit: int = 50) -> list[NormalizedJob]:
        url = f"https://api.adzuna.com/v1/api/jobs/{self.country}/search/1"
        params = {
            "app_id": self.app_id,
            "app_key": self.app_key,
            "results_per_page": min(50, limit),
            "what": query or "software engineer",
        }
        async with self._client_factory(timeout=10.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            payload = response.json()

        raw_jobs = payload.get("results") if isinstance(payload, dict) else []
        if not isinstance(raw_jobs, list):
            return []

        results: list[NormalizedJob] = []
        for item in raw_jobs[:limit]:
            if not isinstance(item, dict):
                continue
            mapped = {
                "id": item.get("id"),
                "title": item.get("title"),
                "company_name": (item.get("company") or {}).get("display_name")
                if isinstance(item.get("company"), dict)
                else item.get("company"),
                "location": (item.get("location") or {}).get("display_name")
                if isinstance(item.get("location"), dict)
                else item.get("location"),
                "description": item.get("description"),
                "url": item.get("redirect_url"),
                "publication_date": item.get("created"),
                "salary_min": item.get("salary_min"),
                "salary_max": item.get("salary_max"),
                "category": (item.get("category") or {}).get("label")
                if isinstance(item.get("category"), dict)
                else "Engineering",
                "job_type": item.get("contract_time") or "Full-time",
            }
            normalized = normalize_external_item(mapped, source=self.source_name, default_remote=None)
            if normalized is not None:
                results.append(normalized)
        return results


class ExternalJsonFeedProvider(JobProvider):
    """Generic provider for any configured external JSON job feed."""

    source_name = "external_feed"

    def __init__(
        self,
        feed_url: str,
        *,
        client_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.feed_url = feed_url
        self._client_factory = client_factory or httpx.AsyncClient

    async def fetch_jobs(self, *, query: str | None = None, limit: int = 50) -> list[NormalizedJob]:
        async with self._client_factory(timeout=10.0) as client:
            response = await client.get(self.feed_url)
            response.raise_for_status()
            payload = response.json()

        if isinstance(payload, list):
            raw_jobs = payload
        elif isinstance(payload, dict):
            raw_jobs = payload.get("jobs") or payload.get("data") or payload.get("results") or []
        else:
            raw_jobs = []
        if not isinstance(raw_jobs, list):
            return []

        q = (query or "").strip().lower()
        results: list[NormalizedJob] = []
        for item in raw_jobs:
            if not isinstance(item, dict):
                continue
            normalized = normalize_external_item(item, source=self.source_name, default_remote=None)
            if normalized is None:
                continue
            if q and q not in f"{normalized.title} {normalized.company} {normalized.description}".lower():
                continue
            results.append(normalized)
            if len(results) >= limit:
                break
        return results


def normalize_external_item(
    item: dict[str, Any],
    *,
    source: str,
    default_remote: bool | None = None,
) -> NormalizedJob | None:
    title = strip_html(str(item.get("title") or ""))
    company = strip_html(str(item.get("company_name") or item.get("company") or ""))
    if not title or not company:
        return None

    description_full = strip_html(str(item.get("description") or ""))
    description = description_full[:2400] or f"{title} at {company}."
    raw_tags = item.get("tags") or item.get("skills") or []
    tags = [str(tag) for tag in raw_tags if isinstance(tag, str)]

    explicit_required = item.get("required_skills")
    explicit_preferred = item.get("preferred_skills")
    if isinstance(explicit_required, list) and explicit_required:
        required = canonicalize_skills([str(s) for s in explicit_required])
        preferred = canonicalize_skills([str(s) for s in (explicit_preferred or [])])
    else:
        skills = extract_skills_from_text(f"{title} {description}", tags)
        required = skills[:5]
        preferred = skills[5:10]

    raw_type = item.get("job_type") or item.get("employment_type") or "Full-time"
    if isinstance(raw_type, list):
        raw_type = raw_type[0] if raw_type else "Full-time"
    employment_type = str(raw_type).replace("_", " ").strip().title() or "Full-time"

    location = str(
        item.get("candidate_required_location") or item.get("location") or ("Remote" if default_remote else "Not specified")
    ).strip()
    remote_flag = item.get("remote") if isinstance(item.get("remote"), bool) else default_remote
    work_mode = infer_work_mode(location, title, description, remote_flag)
    level, min_years, max_years, exp_summary = infer_experience(title, description)
    education_req = str(item.get("education_requirement") or "").strip() or infer_education(description)
    salary_range, salary_min, salary_max, salary_currency = parse_salary_info(
        str(item.get("salary") or item.get("salary_range") or ""),
        int(item["salary_min"]) if isinstance(item.get("salary_min"), (int, float)) else None,
        int(item["salary_max"]) if isinstance(item.get("salary_max"), (int, float)) else None,
    )
    apply_url = str(item.get("url") or item.get("apply_url") or "").strip() or None
    external_id = _stable_external_id(
        source,
        item.get("id") or item.get("slug") or item.get("external_id"),
        title,
        company,
        apply_url,
    )
    posted_at = parse_posted_at(item.get("publication_date") or item.get("created_at") or item.get("posted_at"))
    responsibilities = (
        list(item["responsibilities"])
        if isinstance(item.get("responsibilities"), list) and item["responsibilities"]
        else extract_responsibilities(description)
    )
    category = str(item.get("category") or "Engineering").strip()
    if isinstance(item.get("category"), list):
        category = str(item["category"][0]) if item["category"] else "Engineering"

    return NormalizedJob(
        source=source,
        external_id=external_id,
        title=title[:200],
        company=company[:160],
        company_details={"name": company[:160], "source": source},
        location=location[:160] or "Remote",
        work_mode=work_mode,
        remote=work_mode == "remote",
        experience_level=level,
        min_experience_years=min_years,
        max_experience_years=max_years,
        experience_requirements=exp_summary[:240],
        education_requirement=education_req[:200],
        employment_type=employment_type[:40],
        category=category[:80],
        salary_range=salary_range[:120],
        salary_min=salary_min,
        salary_max=salary_max,
        salary_currency=salary_currency[:10],
        description=description,
        responsibilities=responsibilities,
        required_skills=required,
        preferred_skills=preferred,
        apply_url=apply_url[:1000] if apply_url else None,
        posted_at=posted_at,
    )


def build_providers(
    settings: Settings,
    *,
    sources: list[str] | None = None,
    client_factory: Callable[..., Any] | None = None,
) -> list[JobProvider]:
    available: dict[str, JobProvider] = {"curated": CuratedJobProvider()}
    if settings.live_jobs_feed_url:
        available["live"] = RemotiveJobProvider(
            settings.live_jobs_feed_url, client_factory=client_factory
        )
    if settings.arbeitnow_feed_url:
        available["arbeitnow"] = ArbeitnowJobProvider(
            settings.arbeitnow_feed_url, client_factory=client_factory
        )
    if settings.adzuna_app_id and settings.adzuna_app_key:
        available["adzuna"] = AdzunaJobProvider(
            settings.adzuna_app_id,
            settings.adzuna_app_key,
            settings.adzuna_country,
            client_factory=client_factory,
        )
    if settings.external_jobs_feed_url:
        available["external_feed"] = ExternalJsonFeedProvider(
            settings.external_jobs_feed_url, client_factory=client_factory
        )

    if not sources:
        return list(available.values())
    return [available[name] for name in sources if name in available]


async def upsert_jobs(session: AsyncSession, items: list[NormalizedJob]) -> dict[str, int]:
    """Persist normalized jobs into Neon PostgreSQL without creating duplicates."""
    if not items:
        return {"inserted": 0, "updated": 0, "skipped_duplicates": 0}

    # Deduplicate within the incoming batch itself using (source, external_id).
    deduped: dict[tuple[str, str], NormalizedJob] = {}
    skipped_in_batch = 0
    for item in items:
        key = (item.source, item.external_id)
        if key in deduped:
            skipped_in_batch += 1
            continue
        deduped[key] = item

    sources = list({key[0] for key in deduped})
    existing_rows = (
        await session.execute(select(Job).where(Job.source.in_(sources)))
    ).scalars().all()
    existing_map = {(row.source, row.external_id): row for row in existing_rows}

    inserted = 0
    updated = 0
    for key, item in deduped.items():
        row = existing_map.get(key)
        if row is None:
            row = Job(
                source=item.source,
                external_id=item.external_id,
                title=item.title,
                company=item.company,
                company_details=item.company_details,
                location=item.location,
                work_mode=item.work_mode,
                remote=item.remote,
                experience_level=item.experience_level,
                min_experience_years=item.min_experience_years,
                max_experience_years=item.max_experience_years,
                experience_requirements=item.experience_requirements,
                education_requirement=item.education_requirement,
                employment_type=item.employment_type,
                category=item.category,
                salary_range=item.salary_range,
                salary_min=item.salary_min,
                salary_max=item.salary_max,
                salary_currency=item.salary_currency,
                description=item.description,
                responsibilities=item.responsibilities,
                required_skills=item.required_skills,
                preferred_skills=item.preferred_skills,
                apply_url=item.apply_url,
                posted_at=_ensure_utc(item.posted_at),
                is_active=True,
            )
            session.add(row)
            existing_map[key] = row
            inserted += 1
        else:
            row.title = item.title
            row.company = item.company
            row.company_details = item.company_details
            row.location = item.location
            row.work_mode = item.work_mode
            row.remote = item.remote
            row.experience_level = item.experience_level
            row.min_experience_years = item.min_experience_years
            row.max_experience_years = item.max_experience_years
            row.experience_requirements = item.experience_requirements
            row.education_requirement = item.education_requirement
            row.employment_type = item.employment_type
            row.category = item.category
            row.salary_range = item.salary_range
            row.salary_min = item.salary_min
            row.salary_max = item.salary_max
            row.salary_currency = item.salary_currency
            row.description = item.description
            row.responsibilities = item.responsibilities
            row.required_skills = item.required_skills
            row.preferred_skills = item.preferred_skills
            row.apply_url = item.apply_url
            row.posted_at = _ensure_utc(item.posted_at)
            row.is_active = True
            updated += 1

    await session.commit()
    return {
        "inserted": inserted,
        "updated": updated,
        "skipped_duplicates": skipped_in_batch,
    }


async def sync_jobs_from_providers(
    session: AsyncSession,
    settings: Settings,
    *,
    sources: list[str] | None = None,
    query: str | None = None,
    limit_per_provider: int = 30,
    client_factory: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    providers = build_providers(settings, sources=sources, client_factory=client_factory)
    collected: list[NormalizedJob] = []
    provider_status: dict[str, str] = {}

    for provider in providers:
        try:
            fetched = await provider.fetch_jobs(query=query, limit=limit_per_provider)
            collected.extend(fetched)
            provider_status[provider.source_name] = f"ok ({len(fetched)})"
        except Exception as exc:  # noqa: BLE001 - isolate provider failures
            logger.warning("Job provider '%s' failed: %s", provider.source_name, exc)
            provider_status[provider.source_name] = "unavailable"

    counts = await upsert_jobs(session, collected)
    return {
        **counts,
        "total_fetched": len(collected),
        "providers": provider_status,
    }
