"""Learning roadmap generation from skill gaps."""

from __future__ import annotations

import uuid

from app.services.skill_service import RoleNotFoundError, build_skill_gap, find_role


def _task(title: str) -> dict:
    return {"id": str(uuid.uuid4()), "title": title, "completed": False}


def _collect_resources(gaps: list[dict], limit: int = 8) -> list[dict]:
    resources: list[dict] = []
    seen: set[str] = set()
    for gap in gaps:
        for resource in gap["resources"]:
            if resource["url"] in seen:
                continue
            seen.add(resource["url"])
            resources.append(resource)
            if len(resources) >= limit:
                return resources
    return resources


def _generic_plan(target_role: str, hours_per_week: int) -> dict:
    stages = [
        {
            "id": "stage-foundation",
            "title": "Role fundamentals",
            "duration": "Weeks 1-2",
            "focus": ["Role expectations", "Core vocabulary", "Tooling"],
            "tasks": [
                _task("Collect 10 job descriptions and list recurring requirements"),
                _task("Pick 3 core skills and complete one beginner resource for each"),
                _task("Set up a practice repository and weekly learning schedule"),
            ],
            "resources": [],
        },
        {
            "id": "stage-build",
            "title": "Build a proof-of-skill project",
            "duration": "Weeks 3-5",
            "focus": ["Applied practice", "Portfolio", "Feedback"],
            "tasks": [
                _task("Define a small project that solves a real problem"),
                _task("Build and document the project end-to-end"),
                _task("Ask two practitioners for feedback and iterate"),
            ],
            "resources": [],
        },
        {
            "id": "stage-position",
            "title": "Package and apply",
            "duration": "Weeks 6-8",
            "focus": ["Resume", "Networking", "Interviews"],
            "tasks": [
                _task("Tailor your resume with quantified project outcomes"),
                _task("Reach out to 5 people in the target role"),
                _task("Practise 6 STAR stories and 2 project deep-dives"),
            ],
            "resources": [],
        },
    ]
    return {
        "target_role": target_role,
        "summary": (
            f"An {max(2, round(18 / hours_per_week))}-week starter plan for {target_role}. "
            "Adjust the pace to your available time and keep one project as the anchor."
        ),
        "stages": stages,
    }


def build_roadmap(
    target_role: str, current_skills: list[str] | None, hours_per_week: int = 6
) -> dict:
    try:
        role = find_role(target_role)
    except RoleNotFoundError:
        return _generic_plan(target_role, hours_per_week)

    gap = build_skill_gap(role["name"], current_skills)
    gaps = gap["gaps"]
    core_gaps = [item for item in gaps if item["importance"] == "core"]
    advanced_gaps = [item for item in gaps if item["importance"] != "core"]

    if not gaps:
        stages = [
            {
                "id": "stage-depth",
                "title": "Go from capable to compelling",
                "duration": "Weeks 1-2",
                "focus": ["Depth", "Architecture", "Mentoring"],
                "tasks": [
                    _task("Rebuild one project with production-grade structure and tests"),
                    _task("Write a short case study explaining your trade-offs"),
                    _task("Give or receive a code/design review with a practitioner"),
                ],
                "resources": [],
            },
            {
                "id": "stage-proof",
                "title": "Build visible proof",
                "duration": "Weeks 3-4",
                "focus": ["Portfolio", "Communication", "Networking"],
                "tasks": [
                    _task("Publish a portfolio case study for your strongest project"),
                    _task("Share a technical write-up in a community you respect"),
                    _task("Ask three people for feedback on your positioning"),
                ],
                "resources": [],
            },
            {
                "id": "stage-interview",
                "title": "Interview and negotiate",
                "duration": "Weeks 5-6",
                "focus": ["Interviewing", "Storytelling", "Offers"],
                "tasks": [
                    _task("Prepare six STAR stories with measurable outcomes"),
                    _task("Run two mock interviews and note recurring feedback"),
                    _task("Research compensation ranges and your walk-away point"),
                ],
                "resources": [],
            },
        ]
        return {
            "target_role": role["name"],
            "summary": (
                f"You already cover the core {role['name']} stack. This plan focuses on depth, "
                "visible proof and interview readiness."
            ),
            "stages": stages,
        }

    pause_weeks = 1 if hours_per_week < 5 else 2
    stages: list[dict] = []

    foundation_skills = [item["skill"] for item in core_gaps[:3]] or [item["skill"] for item in gaps[:2]]
    stages.append(
        {
            "id": "stage-foundation",
            "title": "Close the core gaps",
            "duration": f"Weeks 1-{max(2, pause_weeks * 2)}",
            "focus": foundation_skills,
            "tasks": [
                _task(f"Complete a beginner-to-intermediate resource for {skill}")
                for skill in foundation_skills
            ]
            + [_task("Add each new skill to your resume's Skills section with evidence")],
            "resources": _collect_resources(gaps, 5),
        }
    )

    applied_skills = [item["skill"] for item in (core_gaps[3:] + advanced_gaps)[:4]]
    if applied_skills:
        stages.append(
            {
                "id": "stage-applied",
                "title": "Apply the skills",
                "duration": f"Weeks {max(3, pause_weeks * 2 + 1)}-{max(4, pause_weeks * 2 + 2)}",
                "focus": applied_skills,
                "tasks": [
                    _task(f"Build a focused exercise using {skill}") for skill in applied_skills
                ]
                + [_task("Write tests and document what you learned")],
                "resources": _collect_resources(gaps[3:], 5),
            }
        )

    stages.append(
        {
            "id": "stage-portfolio",
            "title": "Ship a portfolio project",
            "duration": "Weeks 4-6",
            "focus": ["End-to-end delivery", "Impact", "Storytelling"],
            "tasks": [
                _task(f"Design a small project that combines {', '.join(foundation_skills[:2])}"),
                _task("Ship it publicly with a README and screenshots"),
                _task("Write a short case study covering the problem, approach and result"),
                _task("Ask for feedback from two people in the field"),
            ],
            "resources": _collect_resources(gaps, 4),
        }
    )

    stages.append(
        {
            "id": "stage-interview",
            "title": "Prepare for the market",
            "duration": "Weeks 7-8",
            "focus": ["Resume", "Networking", "Interviews"],
            "tasks": [
                _task("Run the Resume Analyzer and fix every high-priority suggestion"),
                _task("Shortlist 10 matching roles and tailor your resume for the top 5"),
                _task("Prepare STAR stories around your new project"),
                _task("Schedule two mock interviews or peer practice sessions"),
            ],
            "resources": [],
        }
    )

    total_gap_count = len(gaps)
    summary = (
        f"A structured plan for {role['name']} built from your {total_gap_count} current skill "
        f"gaps. At about {hours_per_week} hours per week, treat the durations as a guide and "
        "prioritise finishing one visible project over collecting tutorials."
    )
    return {"target_role": role["name"], "summary": summary, "stages": stages}
