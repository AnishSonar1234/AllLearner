"""Skill catalogue lookups and gap analysis."""

from __future__ import annotations

from app.data.skills_catalog import (
    ROLE_BY_NAME,
    ROLE_BY_SLUG,
    ROLE_CATALOG,
    SKILL_RESOURCES,
    canonicalize_skills,
)


class RoleNotFoundError(ValueError):
    pass


def _role_summary(role: dict) -> dict:
    return {
        "slug": role["slug"],
        "name": role["name"],
        "description": role["description"],
        "core_skills": role["core_skills"],
        "advanced_skills": role["advanced_skills"],
        "tools": role["tools"],
    }


def list_roles() -> list[dict]:
    return [_role_summary(role) for role in ROLE_CATALOG]


def find_role(identifier: str) -> dict:
    needle = (identifier or "").strip().lower()
    role = ROLE_BY_SLUG.get(needle) or ROLE_BY_NAME.get(needle)
    if role is None:
        # Accept a role name with flexible spacing/casing.
        for candidate in ROLE_CATALOG:
            if candidate["name"].lower() == " ".join(needle.split()):
                role = candidate
                break
    if role is None:
        raise RoleNotFoundError(f"Unknown role '{identifier}'")
    return role


def _resources_for(skill: str) -> list[dict]:
    return SKILL_RESOURCES.get(skill, [])


def build_skill_gap(identifier: str, current_skills: list[str] | None) -> dict:
    role = find_role(identifier)
    canonical = canonicalize_skills(current_skills)
    canonical_lookup = {skill.lower() for skill in canonical}

    weighted_skills: list[tuple[str, str, int]] = []
    for skill in role["core_skills"]:
        weighted_skills.append((skill, "core", 3))
    for skill in role["advanced_skills"]:
        weighted_skills.append((skill, "advanced", 2))
    for skill in role["tools"]:
        weighted_skills.append((skill, "tool", 1))

    total_weight = sum(weight for _, _, weight in weighted_skills) or 1
    matched_weight = 0
    matched: list[tuple[str, int]] = []
    gaps: list[dict] = []

    for skill, importance, weight in weighted_skills:
        if skill.lower() in canonical_lookup:
            matched_weight += weight
            matched.append((skill, weight))
            continue
        priority = "high" if importance == "core" else "medium" if importance == "advanced" else "low"
        gaps.append(
            {
                "skill": skill,
                "importance": importance,
                "priority": priority,
                "resources": _resources_for(skill),
            }
        )

    gaps.sort(key=lambda item: ({"high": 0, "medium": 1, "low": 2}[item["priority"]], item["skill"]))
    strengths = [skill for skill, _ in sorted(matched, key=lambda item: item[1], reverse=True)]
    readiness = round((matched_weight / total_weight) * 100)

    focus = [gap["skill"] for gap in gaps[:5]]
    next_steps: list[str] = []
    if focus:
        next_steps.append(
            f"Start with {focus[0]} — it has the highest impact for a {role['name']} role."
        )
        next_steps.append(
            "Build one small project per core skill and add the outcome to your resume."
        )
        if role["advanced_skills"]:
            next_steps.append(
                "Once the core is comfortable, layer in "
                + ", ".join(role["advanced_skills"][:2])
                + " through a portfolio project."
            )
    else:
        next_steps.append("You already cover this role's core stack — focus on depth and proof of impact.")
        next_steps.append("Ship one substantial project and prepare stories around trade-offs you made.")

    return {
        "role": _role_summary(role),
        "readiness_score": readiness,
        "matched_skills": [skill for skill, _ in matched],
        "strengths": strengths,
        "gaps": gaps,
        "recommended_focus": focus,
        "next_steps": next_steps,
    }


def target_skills_for_role(identifier: str | None) -> list[str]:
    """Return the core+advanced+tool skills for a role, ignoring unknown roles."""
    if not identifier:
        return []
    try:
        role = find_role(identifier)
    except RoleNotFoundError:
        return []
    return role["core_skills"] + role["advanced_skills"] + role["tools"]
