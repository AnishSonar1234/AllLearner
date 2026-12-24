"""RAG pipeline: document chunking, incremental user indexing, semantic retrieval & citations."""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.data.skills_catalog import canonicalize_skills
from app.db.models import (
    Application,
    CalendarEvent,
    Job,
    JobMatchResult,
    LearningRoadmap,
    Profile,
    Resume,
    Roadmap,
    RoadmapModule,
    SavedJob,
    SkillAssessment,
)
from app.services.embedding_service import (
    EmbeddingError,
    EmbeddingProvider,
    LocalHashEmbeddingProvider,
    cosine_similarity,
    get_embedding_provider,
)
from app.services.skill_service import RoleNotFoundError, build_skill_gap
from app.services.vector_store import (
    ChunkToStore,
    VectorSearchHit,
    VectorStore,
    get_vector_store,
)

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class SourceDocument:
    source_type: str
    source_id: str
    source_label: str
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class RetrievedChunk:
    ref: str
    source_type: str
    source_id: str
    source_label: str
    snippet: str
    content: str
    score: float
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_source_dict(self) -> dict[str, Any]:
        return {
            "ref": self.ref,
            "source_type": self.source_type,
            "source_id": self.source_id,
            "source_label": self.source_label,
            "snippet": self.snippet,
            "score": self.score,
            "metadata": self.metadata,
        }


@dataclass(slots=True)
class RagRetrievalResult:
    chunks: list[RetrievedChunk] = field(default_factory=list)
    backend: str = "in_memory"
    embedding_provider: str = "local"
    embedding_model: str = ""
    indexed_chunks: int = 0


def _hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def chunk_text(
    text: str,
    *,
    chunk_size: int = 750,
    chunk_overlap: int = 120,
) -> list[str]:
    """Split text into overlapping, boundary-aware chunks."""
    cleaned = re.sub(r"\r\n?", "\n", (text or "").strip())
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    if not cleaned:
        return []

    chunk_size = max(160, int(chunk_size))
    chunk_overlap = max(0, min(chunk_size // 2, int(chunk_overlap)))

    if len(cleaned) <= chunk_size:
        return [cleaned]

    # Prefer paragraph/sentence boundaries before hard slicing.
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", cleaned) if p.strip()]
    units: list[str] = []
    for para in paragraphs:
        if len(para) <= chunk_size:
            units.append(para)
        else:
            sentences = re.split(r"(?<=[.!?])\s+", para)
            for sent in sentences:
                sent = sent.strip()
                if not sent:
                    continue
                if len(sent) <= chunk_size:
                    units.append(sent)
                else:
                    step = max(80, chunk_size - chunk_overlap)
                    for start in range(0, len(sent), step):
                        units.append(sent[start : start + chunk_size].strip())

    chunks: list[str] = []
    current = ""
    for unit in units:
        candidate = f"{current}\n{unit}".strip() if current else unit
        if len(candidate) <= chunk_size:
            current = candidate
            continue
        if current:
            chunks.append(current)
            if chunk_overlap > 0:
                tail = current[-chunk_overlap:].strip()
                current = f"{tail}\n{unit}".strip() if tail else unit
            else:
                current = unit
        else:
            chunks.append(unit[:chunk_size])
            current = unit[chunk_size - chunk_overlap :].strip() if chunk_overlap > 0 else ""

    if current:
        chunks.append(current)
    return chunks


def _snippet(text: str, max_len: int = 240) -> str:
    compact = " ".join(text.split())
    if len(compact) <= max_len:
        return compact
    return compact[: max_len - 3].rstrip() + "..."


async def collect_user_career_documents(
    session: AsyncSession,
    *,
    user_id: UUID,
    active_resume_id: UUID | None = None,
) -> list[SourceDocument]:
    """Load all career context owned by ``user_id`` as structured RAG source documents.

    Every single query is strictly scoped to ``user_id``. Never leaks another user's data.
    """
    docs: list[SourceDocument] = []

    profile = await session.get(Profile, user_id)
    profile_skills: list[str] = []
    target_role = ""
    if profile is not None:
        profile_skills = canonicalize_skills(list(profile.skills or []))
        target_role = (profile.target_role or "").strip()
        profile_lines = [
            f"Candidate profile for {profile.full_name or 'user'}.",
            f"Target role: {target_role or 'Not set'}.",
        ]
        if profile.headline:
            profile_lines.append(f"Headline: {profile.headline}.")
        if profile.location:
            profile_lines.append(f"Location: {profile.location}.")
        if profile.bio:
            profile_lines.append(f"Bio: {profile.bio}")
        if profile_skills:
            profile_lines.append(f"Technical skills: {', '.join(profile_skills)}.")
        docs.append(
            SourceDocument(
                source_type="profile",
                source_id=str(profile.id),
                source_label="Career Profile",
                content="\n".join(profile_lines),
                metadata={"target_role": target_role},
            )
        )

    # Latest resume (or explicitly selected resume owned by this user)
    resume: Resume | None = None
    if active_resume_id is not None:
        resume = (
            await session.execute(
                select(Resume).where(Resume.id == active_resume_id, Resume.user_id == user_id)
            )
        ).scalar_one_or_none()
    if resume is None:
        resume = (
            await session.execute(
                select(Resume)
                .where(Resume.user_id == user_id)
                .order_by(Resume.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

    detected_skills: list[str] = []
    if resume is not None:
        analysis = resume.analysis if isinstance(resume.analysis, dict) else {}
        skills_block = analysis.get("skills") if isinstance(analysis.get("skills"), dict) else {}
        detected_skills = canonicalize_skills([str(s) for s in skills_block.get("detected", [])])

        if (resume.extracted_text or "").strip():
            docs.append(
                SourceDocument(
                    source_type="resume",
                    source_id=str(resume.id),
                    source_label=f"Resume: {resume.filename}",
                    content=resume.extracted_text.strip(),
                    metadata={"filename": resume.filename, "ats_score": resume.ats_score},
                )
            )

        sections = analysis.get("sections") or []
        present = [s["name"] for s in sections if isinstance(s, dict) and s.get("present")]
        missing = [s["name"] for s in sections if isinstance(s, dict) and not s.get("present")]
        strengths = [str(x) for x in (analysis.get("strengths") or [])][:6]
        suggestions = [str(x) for x in (analysis.get("suggestions") or [])][:6]
        analysis_lines = [
            f"Resume analysis for {resume.filename}: ATS score {resume.ats_score}/100 ({analysis.get('grade', '')}).",
            f"Summary: {analysis.get('summary', '')}",
            f"Present sections: {', '.join(present) or 'None'}.",
            f"Missing sections: {', '.join(missing) or 'None'}.",
            f"Detected skills: {', '.join(detected_skills) or 'None'}.",
        ]
        if strengths:
            analysis_lines.append("Strengths: " + " | ".join(strengths))
        if suggestions:
            analysis_lines.append("Suggestions: " + " | ".join(suggestions))
        docs.append(
            SourceDocument(
                source_type="resume_analysis",
                source_id=str(resume.id),
                source_label=f"ATS Analysis: {resume.filename} ({resume.ats_score}/100)",
                content="\n".join(analysis_lines),
                metadata={"ats_score": resume.ats_score, "grade": analysis.get("grade", "")},
            )
        )

    # Skill gap analysis derived from target role + user skills
    combined_skills = canonicalize_skills(profile_skills + detected_skills)
    if target_role:
        try:
            gap = build_skill_gap(target_role, combined_skills)
            gap_names = [f"{g['skill']} ({g['priority']})" for g in gap["gaps"][:12]]
            gap_text = "\n".join(
                [
                    f"Skill gap analysis for target role {gap['role']['name']}: readiness score {gap['readiness_score']}%.",
                    f"Matched skills: {', '.join(gap['matched_skills']) or 'None'}.",
                    f"Missing skills: {', '.join(gap_names) or 'None'}.",
                    f"Recommended focus: {', '.join(gap['recommended_focus']) or 'None'}.",
                    "Next steps: " + " | ".join(gap["next_steps"]),
                ]
            )
            docs.append(
                SourceDocument(
                    source_type="skill_gap",
                    source_id=gap["role"]["slug"],
                    source_label=f"Skill Gaps: {gap['role']['name']}",
                    content=gap_text,
                    metadata={"readiness_score": gap["readiness_score"]},
                )
            )
        except RoleNotFoundError:
            pass

    # Latest learning roadmap
    roadmap = (
        await session.execute(
            select(Roadmap)
            .where(Roadmap.user_id == user_id)
            .order_by(Roadmap.updated_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if roadmap is not None:
        stages = roadmap.items if isinstance(roadmap.items, list) else []
        lines = [
            f"Learning roadmap for {roadmap.target_role}: {roadmap.summary}",
        ]
        for stage in stages[:8]:
            if not isinstance(stage, dict):
                continue
            tasks = stage.get("tasks") or []
            done = sum(1 for t in tasks if isinstance(t, dict) and t.get("completed"))
            focus = ", ".join(str(f) for f in (stage.get("focus") or [])[:6])
            lines.append(
                f"Stage: {stage.get('title', 'Stage')} ({stage.get('duration', '')}) — "
                f"{done}/{len(tasks)} tasks complete. Focus: {focus}."
            )
        docs.append(
            SourceDocument(
                source_type="roadmap",
                source_id=str(roadmap.id),
                source_label=f"Roadmap: {roadmap.target_role}",
                content="\n".join(lines),
                metadata={"target_role": roadmap.target_role},
            )
        )

    # Job recommendations / match results
    match_rows = (
        await session.execute(
            select(JobMatchResult, Job)
            .join(Job, Job.id == JobMatchResult.job_id)
            .where(JobMatchResult.user_id == user_id)
            .order_by(JobMatchResult.match_score.desc())
            .limit(8)
        )
    ).all()
    for match, job in match_rows:
        content = "\n".join(
            [
                f"Recommended job: {job.title} at {job.company} ({job.location}, {job.work_mode}, {job.experience_level}).",
                f"Match score: {match.match_score}/100 (skills {match.skill_score}, semantic {match.semantic_score}, experience {match.experience_score}, education {match.education_score}).",
                f"Matched skills: {', '.join(match.matched_skills or []) or 'None'}.",
                f"Missing skills: {', '.join(match.missing_skills or []) or 'None'}.",
                f"Required skills: {', '.join(job.required_skills or [])}.",
                f"Explanation: {match.recommendation_explanation or job.description[:320]}",
            ]
        )
        docs.append(
            SourceDocument(
                source_type="job_match",
                source_id=str(job.id),
                source_label=f"Job Match: {job.title} @ {job.company} ({match.match_score}%)",
                content=content,
                metadata={"job_id": str(job.id), "match_score": match.match_score},
            )
        )

    # Saved jobs
    saved_rows = (
        await session.execute(
            select(SavedJob, Job)
            .join(Job, Job.id == SavedJob.job_id)
            .where(SavedJob.user_id == user_id)
            .order_by(SavedJob.created_at.desc())
            .limit(10)
        )
    ).all()
    for saved, job in saved_rows:
        note_line = f"Notes: {saved.notes}." if saved.notes else ""
        content = "\n".join(
            part
            for part in (
                f"Saved job: {job.title} at {job.company} ({job.location}, {job.work_mode}).",
                f"Required skills: {', '.join(job.required_skills or [])}.",
                f"Description: {job.description[:500]}",
                note_line,
            )
            if part
        )
        docs.append(
            SourceDocument(
                source_type="saved_job",
                source_id=str(job.id),
                source_label=f"Saved Job: {job.title} @ {job.company}",
                content=content,
                metadata={"job_id": str(job.id)},
            )
        )

    # Application tracker progress
    app_rows = (
        await session.execute(
            select(Application, Job)
            .join(Job, Job.id == Application.job_id)
            .where(Application.user_id == user_id)
            .order_by(Application.updated_at.desc())
            .limit(15)
        )
    ).all()
    for app_item, job in app_rows:
        lines = [
            f"Application for {job.title} at {job.company}: status={app_item.status}.",
        ]
        if app_item.applied_at:
            lines.append(f"Applied on: {app_item.applied_at.date().isoformat()}.")
        if app_item.interview_date:
            lines.append(f"Interview scheduled: {app_item.interview_date.isoformat()}.")
        if app_item.notes:
            lines.append(f"Notes: {app_item.notes}.")
        docs.append(
            SourceDocument(
                source_type="application",
                source_id=str(app_item.id),
                source_label=f"Application: {job.title} @ {job.company} ({app_item.status})",
                content="\n".join(lines),
                metadata={"job_id": str(job.id), "status": app_item.status},
            )
        )

    # Week 5 confirmed skill assessments
    assessment_rows = (
        await session.execute(
            select(SkillAssessment)
            .where(SkillAssessment.user_id == user_id)
            .order_by(SkillAssessment.skill.asc())
        )
    ).scalars().all()
    if assessment_rows:
        grouped: dict[str, list[str]] = {}
        for row in assessment_rows:
            tag = "" if row.user_confirmed else " (unverified)"
            grouped.setdefault(row.proficiency, []).append(f"{row.skill}{tag}")
        lines = ["Confirmed and tracked skill assessments:"]
        for level in ("strong", "intermediate", "beginner", "missing"):
            if grouped.get(level):
                lines.append(f"{level.title()}: {', '.join(grouped[level])}.")
        docs.append(
            SourceDocument(
                source_type="skill_assessment",
                source_id=str(user_id),
                source_label="Skill Proficiency Assessments",
                content="\n".join(lines),
                metadata={"count": len(assessment_rows)},
            )
        )

    # Week 5 dynamic learning roadmap
    planner_rm = (
        await session.execute(
            select(LearningRoadmap)
            .where(LearningRoadmap.user_id == user_id, LearningRoadmap.is_active.is_(True))
            .order_by(LearningRoadmap.updated_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if planner_rm is not None:
        modules = (
            await session.execute(
                select(RoadmapModule)
                .where(RoadmapModule.roadmap_id == planner_rm.id, RoadmapModule.user_id == user_id)
                .order_by(RoadmapModule.order_index.asc())
            )
        ).scalars().all()
        lines = [
            f"Active Learning Roadmap v{planner_rm.version} for {planner_rm.target_role}: "
            f"{planner_rm.progress_pct}% complete, readiness {planner_rm.readiness_score}%.",
            planner_rm.summary,
        ]
        for mod in modules[:8]:
            lines.append(
                f"Week {mod.week_number}: {mod.title} [{mod.priority} priority, {mod.status}, "
                f"{mod.progress_pct}%] — Focus: {', '.join(mod.focus_skills or [])}."
            )
        docs.append(
            SourceDocument(
                source_type="learning_roadmap",
                source_id=str(planner_rm.id),
                source_label=f"Learning Roadmap: {planner_rm.target_role} (v{planner_rm.version})",
                content="\n".join(lines),
                metadata={"progress_pct": planner_rm.progress_pct, "readiness_score": planner_rm.readiness_score},
            )
        )

    # Upcoming calendar events & study schedule (next 14 days, strictly user-scoped)
    upcoming_events = (
        await session.execute(
            select(CalendarEvent)
            .where(CalendarEvent.user_id == user_id, CalendarEvent.completed.is_(False))
            .order_by(CalendarEvent.event_date.asc(), CalendarEvent.start_time.asc())
            .limit(10)
        )
    ).scalars().all()
    if upcoming_events:
        ev_lines = ["Upcoming scheduled career & study calendar events:"]
        for ev in upcoming_events:
            slot = f" {ev.start_time.strftime('%H:%M')}" if ev.start_time else ""
            ev_lines.append(
                f"- {ev.event_date.isoformat()}{slot}: {ev.title} "
                f"[{ev.event_type}, {ev.priority} priority, {ev.status}]"
            )
        docs.append(
            SourceDocument(
                source_type="calendar",
                source_id=str(user_id),
                source_label="Upcoming Study & Career Calendar",
                content="\n".join(ev_lines),
                metadata={"count": len(upcoming_events)},
            )
        )

    return docs


def _build_ephemeral_jd_chunks(
    job_title: str,
    job_description: str,
    *,
    chunk_size: int,
    chunk_overlap: int,
) -> list[tuple[str, str, str]]:
    if not (job_title or job_description):
        return []
    combined = f"Target job title: {job_title}\n{job_description}".strip()
    label = f"Target Job: {job_title}" if job_title else "Provided Job Description"
    return [
        ("job_description", label, piece)
        for piece in chunk_text(combined, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    ]


async def _safe_embed(
    provider: EmbeddingProvider, texts: list[str], dims: int
) -> tuple[EmbeddingProvider, list[list[float]]]:
    if not texts:
        return provider, []
    try:
        vectors = await provider.embed_texts(texts)
        return provider, vectors
    except EmbeddingError:
        logger.warning(
            "Embedding provider '%s' failed; falling back to local embeddings",
            provider.provider_name,
            exc_info=True,
        )
        fallback = LocalHashEmbeddingProvider(dimensions=dims)
        return fallback, await fallback.embed_texts(texts)


async def sync_user_rag_index(
    session: AsyncSession,
    *,
    user_id: UUID,
    settings: Settings,
    active_resume_id: UUID | None = None,
    force: bool = False,
) -> tuple[VectorStore, EmbeddingProvider, int]:
    """Incrementally chunk, embed, and upsert all career documents for ``user_id``."""
    vector_store = await get_vector_store(session, settings)
    provider = get_embedding_provider(settings)
    docs = await collect_user_career_documents(
        session,
        user_id=user_id,
        active_resume_id=active_resume_id,
    )

    chunk_specs: list[tuple[SourceDocument, int, str, str]] = []
    for doc in docs:
        pieces = chunk_text(
            doc.content,
            chunk_size=settings.rag_chunk_size,
            chunk_overlap=settings.rag_chunk_overlap,
        )
        for idx, piece in enumerate(pieces):
            chunk_specs.append((doc, idx, piece, _hash_text(f"{provider.model_name}:{piece}")))

    existing_hashes = {} if force else await vector_store.get_user_chunk_hashes(user_id)
    incoming_keys = {(doc.source_type, doc.source_id, idx) for doc, idx, _, _ in chunk_specs}

    needs_reindex = (
        force
        or set(existing_hashes.keys()) != incoming_keys
        or any(
            existing_hashes.get((doc.source_type, doc.source_id, idx)) != chash
            for doc, idx, _, chash in chunk_specs
        )
    )
    if not needs_reindex:
        return vector_store, provider, len(chunk_specs)

    if not chunk_specs:
        await vector_store.delete_user_chunks(user_id)
        return vector_store, provider, 0

    provider, vectors = await _safe_embed(
        provider,
        [piece for _, _, piece, _ in chunk_specs],
        settings.embedding_dimensions,
    )

    to_store = [
        ChunkToStore(
            source_type=doc.source_type,
            source_id=doc.source_id,
            source_label=doc.source_label,
            chunk_index=idx,
            content=piece,
            content_hash=_hash_text(f"{provider.model_name}:{piece}"),
            metadata=doc.metadata,
            embedding=vec,
            embedding_provider=provider.provider_name,
            embedding_model=provider.model_name,
        )
        for (doc, idx, piece, _), vec in zip(chunk_specs, vectors, strict=True)
    ]
    written = await vector_store.upsert_chunks(user_id, to_store, replace_user_index=True)
    return vector_store, provider, written


async def retrieve_career_context(
    session: AsyncSession | None,
    *,
    user_id: UUID,
    query: str,
    settings: Settings,
    active_resume_id: UUID | None = None,
    job_title: str = "",
    job_description: str = "",
    resume_text_override: str = "",
    top_k: int | None = None,
) -> RagRetrievalResult:
    """Sync user index (when DB is available) and retrieve top-K grounded chunks."""
    resolved_top_k = max(1, int(top_k or settings.rag_top_k))
    provider = get_embedding_provider(settings)
    backend = "in_memory"
    indexed_chunks = 0
    hits: list[VectorSearchHit] = []

    if session is not None:
        vector_store, provider, indexed_chunks = await sync_user_rag_index(
            session,
            user_id=user_id,
            settings=settings,
            active_resume_id=active_resume_id,
        )
        backend = vector_store.backend_name
        provider, q_vecs = await _safe_embed(provider, [query], settings.embedding_dimensions)
        query_vec = q_vecs[0] if q_vecs else []
        if query_vec:
            hits = await vector_store.search(
                user_id,
                query_vec,
                top_k=resolved_top_k,
                min_score=settings.rag_min_score,
            )
            # If the user's index has chunks but none crossed min_score, include top-2 lowest-threshold hits
            # so general questions still receive grounded references.
            if not hits and indexed_chunks > 0:
                hits = await vector_store.search(
                    user_id,
                    query_vec,
                    top_k=min(3, resolved_top_k),
                    min_score=-1.0,
                )
    else:
        query_vec = (await _safe_embed(provider, [query], settings.embedding_dimensions))[1][0]

    # Ephemeral context (pasted JD or resume text override) scored in-memory without leaking into DB.
    ephemeral_docs: list[tuple[str, str, str]] = []
    ephemeral_docs.extend(
        _build_ephemeral_jd_chunks(
            job_title,
            job_description,
            chunk_size=settings.rag_chunk_size,
            chunk_overlap=settings.rag_chunk_overlap,
        )
    )
    if session is None and resume_text_override.strip():
        for piece in chunk_text(
            resume_text_override,
            chunk_size=settings.rag_chunk_size,
            chunk_overlap=settings.rag_chunk_overlap,
        ):
            ephemeral_docs.append(("resume", "Provided Resume Text", piece))

    if ephemeral_docs and query_vec:
        provider, eph_vecs = await _safe_embed(
            provider,
            [piece for _, _, piece in ephemeral_docs],
            settings.embedding_dimensions,
        )
        for idx, ((stype, slabel, piece), vec) in enumerate(zip(ephemeral_docs, eph_vecs, strict=True)):
            sim = cosine_similarity(query_vec, vec)
            hits.append(
                VectorSearchHit(
                    id=f"ephemeral-{stype}-{idx}",
                    source_type=stype,
                    source_id=f"ephemeral-{idx}",
                    source_label=slabel,
                    chunk_index=idx,
                    content=piece,
                    score=round(max(0.0, float(sim)), 4),
                    metadata={"ephemeral": True},
                )
            )

    hits.sort(key=lambda h: h.score, reverse=True)
    top_hits = hits[:resolved_top_k]

    retrieved = [
        RetrievedChunk(
            ref=f"S{idx}",
            source_type=hit.source_type,
            source_id=hit.source_id,
            source_label=hit.source_label,
            snippet=_snippet(hit.content),
            content=hit.content,
            score=hit.score,
            metadata=hit.metadata,
        )
        for idx, hit in enumerate(top_hits, start=1)
    ]

    return RagRetrievalResult(
        chunks=retrieved,
        backend=backend,
        embedding_provider=provider.provider_name,
        embedding_model=provider.model_name,
        indexed_chunks=indexed_chunks,
    )


def format_rag_context(chunks: list[RetrievedChunk]) -> str:
    """Render retrieved chunks into a cited context block for grounded prompting."""
    if not chunks:
        return "No indexed RAG documents were retrieved for this user yet."
    blocks = []
    for chunk in chunks:
        blocks.append(
            f"[{chunk.ref}] ({chunk.source_type} | {chunk.source_label} | relevance={chunk.score:.2f})\n"
            f"{chunk.content}"
        )
    return "\n\n".join(blocks)
