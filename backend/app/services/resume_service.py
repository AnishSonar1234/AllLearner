"""Resume text extraction and deterministic ATS-style analysis."""

from __future__ import annotations

import io
import re
from datetime import UTC, datetime

from docx import Document
from pypdf import PdfReader

from app.data.skills_catalog import (
    SKILL_ALIASES,
    SKILL_RESOURCES,
    canonicalize_skills,
    normalize_skill,
)

MAX_TEXT_CHARS = 80_000
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}

SECTION_PATTERNS = {
    "Contact information": r"(email|phone|linkedin|github|portfolio|contact)",
    "Professional summary": r"(summary|profile|objective|about me)",
    "Work experience": r"(experience|employment|work history|professional experience)",
    "Education": r"(education|degree|university|bachelor|master)",
    "Skills": r"(skills|technologies|tech stack|competencies)",
    "Projects": r"(projects|portfolio|case study|selected work)",
}

ACTION_VERBS = {
    "achieved",
    "built",
    "created",
    "delivered",
    "designed",
    "developed",
    "improved",
    "increased",
    "launched",
    "led",
    "managed",
    "migrated",
    "optimized",
    "reduced",
    "shipped",
    "streamlined",
}

STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "have", "has", "was", "were",
    "are", "you", "your", "our", "their", "will", "can", "not", "but", "into", "using",
    "about", "over", "under", "more", "than", "also", "been", "able", "across", "role",
    "team", "work", "working", "experience", "skills", "project", "projects", "company",
}


class ResumeExtractionError(ValueError):
    pass


def extract_text(filename: str, content_type: str, data: bytes) -> str:
    lower_name = filename.lower()
    suffix = "." + lower_name.rsplit(".", 1)[-1] if "." in lower_name else ""

    try:
        if suffix == ".pdf" or "pdf" in content_type:
            if not data.lstrip()[:5].startswith(b"%PDF-"):
                raise ResumeExtractionError(
                    "Invalid PDF file header. Upload a real text-based PDF resume."
                )
            reader = PdfReader(io.BytesIO(data))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        elif suffix == ".docx" or "wordprocessingml" in content_type:
            if not data[:4].startswith(b"PK\x03\x04"):
                raise ResumeExtractionError(
                    "Invalid DOCX file header. Upload a valid Word (.docx) resume."
                )
            document = Document(io.BytesIO(data))
            text = "\n".join(paragraph.text for paragraph in document.paragraphs)
        elif suffix in {".txt", ".md"} or content_type.startswith("text/"):
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                text = data.decode("latin-1", errors="replace")
        else:
            raise ResumeExtractionError(
                "Unsupported file type. Upload a PDF, DOCX, TXT or Markdown resume."
            )
    except ResumeExtractionError:
        raise
    except Exception as exc:  # noqa: BLE001 - surface a friendly validation error
        raise ResumeExtractionError(
            "We could not read this file. Try exporting it again as PDF or DOCX."
        ) from exc

    text = " ".join(text.replace("\x00", " ").split())
    if len(text) < 40:
        raise ResumeExtractionError(
            "The document appears to be empty or image-only. Use a text-based PDF or DOCX."
        )
    return text[:MAX_TEXT_CHARS]


def _detect_skills(text: str) -> list[str]:
    lowered = text.lower()
    found: set[str] = set()

    for alias, canonical in SKILL_ALIASES.items():
        pattern = r"(?<![a-z0-9])" + re.escape(alias).replace(r"\ ", r"\s+") + r"(?![a-z0-9])"
        if re.search(pattern, lowered):
            found.add(canonical)

    # Include canonical names that do not have an alias entry.
    for canonical in SKILL_RESOURCES:
        if canonical.lower() in lowered and normalize_skill(canonical):
            found.add(canonical)

    return sorted(found, key=str.lower)


def _has_section(text: str, pattern: str) -> bool:
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def _keywords(text: str, detected_skills: list[str]) -> list[str]:
    words = re.findall(r"[A-Za-z][A-Za-z+#.\-]{2,}", text)
    frequencies: dict[str, int] = {}
    for word in words:
        key = word.lower().strip(".-")
        if key in STOP_WORDS or len(key) < 3:
            continue
        frequencies[key] = frequencies.get(key, 0) + 1

    keyword_set = {skill.lower() for skill in detected_skills}
    ranked = sorted(frequencies.items(), key=lambda item: (-item[1], item[0]))
    keywords: list[str] = []
    for word, _ in ranked:
        if word in keyword_set:
            continue
        keywords.append(word)
        if len(keywords) >= 8:
            break
    return detected_skills[:8] + keywords


def analyze_resume(
    text: str,
    *,
    target_role: str | None = None,
    target_skills: list[str] | None = None,
) -> dict:
    lowered = text.lower()
    words = re.findall(r"\b[\w'+#.-]+\b", text)
    word_count = len(words)
    char_count = len(text)
    estimated_pages = max(1, round(word_count / 450, 1))

    detected = _detect_skills(text)
    canonical_targets = canonicalize_skills(target_skills or [])
    if not canonical_targets and target_role:
        from app.services.skill_service import target_skills_for_role

        canonical_targets = target_skills_for_role(target_role)

    detected_lookup = {skill.lower() for skill in detected}
    target_lookup = {skill.lower() for skill in canonical_targets}
    matched = [skill for skill in detected if skill.lower() in target_lookup]
    missing = [skill for skill in canonical_targets if skill.lower() not in detected_lookup]

    sections = []
    present_sections = 0
    for name, pattern in SECTION_PATTERNS.items():
        present = _has_section(text, pattern)
        sections.append({"name": name, "present": present})
        if present:
            present_sections += 1

    has_email = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text) is not None
    has_phone = re.search(r"(\+?\d[\d\s().-]{7,}\d)", text) is not None
    has_links = re.search(r"(https?://|linkedin\.com|github\.com|portfolio)", lowered) is not None

    action_count = sum(1 for verb in ACTION_VERBS if re.search(rf"\b{verb}\b", lowered))
    quantified = len(re.findall(r"(\d+%|\$\s?\d|\b\d{2,}\b)", text))

    score = 0
    score += min(30, present_sections * 5)
    score += min(20, len(detected) * 2)
    if 250 <= word_count <= 900:
        score += 15
    elif 150 <= word_count <= 1200:
        score += 10
    else:
        score += 4
    score += 5 if has_email else 0
    score += 3 if has_phone else 0
    score += 5 if has_links else 0
    score += 10 if action_count >= 5 else 6 if action_count >= 2 else 0
    score += 7 if quantified >= 8 else 4 if quantified >= 3 else 0
    score += 5 if present_sections >= 4 else 0

    ats_score = max(0, min(100, score))
    if ats_score >= 85:
        grade = "Excellent"
    elif ats_score >= 70:
        grade = "Strong"
    elif ats_score >= 55:
        grade = "Developing"
    else:
        grade = "Needs work"

    strengths: list[str] = []
    if detected:
        strengths.append(f"Detected {len(detected)} relevant skills, including {', '.join(detected[:5])}.")
    if present_sections >= 4:
        strengths.append("Clear, ATS-friendly section structure with standard headings.")
    if 250 <= word_count <= 900:
        strengths.append(f"Good resume length ({word_count} words, about {estimated_pages} page(s)).")
    if action_count >= 3:
        strengths.append("Uses action verbs that describe ownership and outcomes.")
    if quantified >= 3:
        strengths.append("Includes quantified evidence of impact.")
    if has_links:
        strengths.append("Links to an online presence (portfolio, GitHub or LinkedIn).")
    if not strengths:
        strengths.append("You have a starting point — the priority is structure, skills and evidence.")

    suggestions: list[str] = []
    missing_sections = [section["name"] for section in sections if not section["present"]]
    if missing_sections:
        suggestions.append("Add clear headings for: " + ", ".join(missing_sections[:3]) + ".")
    if not has_email or not has_phone:
        suggestions.append("Add a professional email and phone number at the top of the resume.")
    if not has_links:
        suggestions.append("Link to your GitHub, portfolio or LinkedIn so recruiters can verify your work.")
    if word_count < 200:
        suggestions.append("Add more detail about projects, responsibilities and measurable outcomes.")
    if word_count > 1000:
        suggestions.append("Trim to one or two pages by removing repetitive or unrelated content.")
    if action_count < 3:
        suggestions.append("Start bullet points with action verbs such as built, led, improved or shipped.")
    if quantified < 3:
        suggestions.append("Quantify impact — for example latency reduced by 30% or 5k monthly users.")
    if missing:
        suggestions.append(
            "For a " + (target_role or "target") + " role, highlight these skills if you have them: "
            + ", ".join(missing[:5])
            + "."
        )
    if not detected:
        suggestions.append("Create a dedicated Skills section so ATS software can find your keywords.")
    if len(suggestions) < 3:
        suggestions.append("Tailor the summary to each role and mirror language from the job description.")
    if len(suggestions) < 3:
        suggestions.append("Ask a peer to review for clarity, grammar and specific impact.")

    if ats_score >= 85:
        summary = "Excellent foundation. Your resume is structured, searchable and evidence-led."
    elif ats_score >= 70:
        summary = "Strong resume with good structure. A few targeted additions will make it stand out."
    elif ats_score >= 55:
        summary = "Solid base, but ATS visibility and measurable impact can be strengthened."
    else:
        summary = "This resume needs structural and content work before it is ATS-ready."

    return {
        "ats_score": ats_score,
        "grade": grade,
        "summary": summary,
        "sections": sections,
        "skills": {"detected": detected, "matched": matched, "missing": missing},
        "strengths": strengths,
        "suggestions": suggestions[:8],
        "stats": {
            "word_count": word_count,
            "character_count": char_count,
            "estimated_pages": estimated_pages,
            "has_email": has_email,
            "has_phone": has_phone,
            "has_links": has_links,
        },
        "keywords": _keywords(text, detected)[:16],
    }


def analyzed_at_now() -> datetime:
    return datetime.now(UTC)
