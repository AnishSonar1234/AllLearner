"""Curated sample job roles used by the recommendations engine.

These are illustrative roles (not live third-party listings). The service layer
is provider-agnostic so a real job board integration can replace this dataset
without changing the API response shape.
"""

from __future__ import annotations

JOBS: list[dict] = [
    {
        "id": "role-001",
        "title": "Junior Frontend Engineer",
        "company": "Northwind Labs",
        "location": "Remote (Global)",
        "remote": True,
        "level": "entry",
        "employment_type": "Full-time",
        "salary_range": "$65k - $85k",
        "category": "Engineering",
        "description": (
            "Join a small product team building a analytics dashboard in React and TypeScript. "
            "You will ship user-facing features, pair with designers, and grow through code review."
        ),
        "required_skills": ["HTML/CSS", "JavaScript", "React", "Git"],
        "preferred_skills": ["TypeScript", "Testing", "Tailwind CSS", "Accessibility"],
        "posted_days_ago": 3,
    },
    {
        "id": "role-002",
        "title": "Backend Engineer (Python)",
        "company": "Cobalt Systems",
        "location": "Hybrid - Berlin, DE",
        "remote": False,
        "level": "mid",
        "employment_type": "Full-time",
        "salary_range": "€70k - €92k",
        "category": "Engineering",
        "description": (
            "Design FastAPI services and PostgreSQL schemas for a logistics platform. "
            "Own API reliability, testing and performance as the product scales across Europe."
        ),
        "required_skills": ["Python", "FastAPI", "PostgreSQL", "REST APIs", "Git"],
        "preferred_skills": ["Docker", "System Design", "Testing", "Redis"],
        "posted_days_ago": 6,
    },
    {
        "id": "role-003",
        "title": "Full-Stack Developer",
        "company": "BrightPath Health",
        "location": "Remote (US)",
        "remote": True,
        "level": "mid",
        "employment_type": "Full-time",
        "salary_range": "$95k - $120k",
        "category": "Engineering",
        "description": (
            "Build patient-facing workflows with React, TypeScript and Node.js. "
            "Work across the stack with a strong focus on accessibility and data privacy."
        ),
        "required_skills": ["React", "TypeScript", "Node.js", "SQL", "Git"],
        "preferred_skills": ["System Design", "Testing", "Docker", "Accessibility"],
        "posted_days_ago": 2,
    },
    {
        "id": "role-004",
        "title": "Data Analyst",
        "company": "Fernway Retail",
        "location": "Remote (EU)",
        "remote": True,
        "level": "entry",
        "employment_type": "Full-time",
        "salary_range": "€45k - €60k",
        "category": "Data",
        "description": (
            "Answer commercial questions with SQL and dashboards. Partner with category managers "
            "to measure promotions and communicate findings to non-technical stakeholders."
        ),
        "required_skills": ["SQL", "Excel", "Data Analysis", "Data Visualization"],
        "preferred_skills": ["Tableau", "Statistics", "Python", "Storytelling"],
        "posted_days_ago": 8,
    },
    {
        "id": "role-005",
        "title": "Product Analyst",
        "company": "Luma Finance",
        "location": "Remote (US)",
        "remote": True,
        "level": "mid",
        "employment_type": "Full-time",
        "salary_range": "$88k - $110k",
        "category": "Data",
        "description": (
            "Own product analytics for a fintech onboarding funnel. Run experiments, build metric "
            "frameworks and turn insights into prioritised product bets."
        ),
        "required_skills": ["SQL", "Analytics", "A/B Testing", "Data Visualization"],
        "preferred_skills": ["Python", "Statistics", "Communication", "dbt"],
        "posted_days_ago": 5,
    },
    {
        "id": "role-006",
        "title": "Machine Learning Engineer",
        "company": "Helix AI",
        "location": "Hybrid - London, UK",
        "remote": False,
        "level": "mid",
        "employment_type": "Full-time",
        "salary_range": "£80k - £110k",
        "category": "Data",
        "description": (
            "Train and deploy NLP models for document understanding. You will work with data "
            "scientists to evaluate models and ship reliable inference services."
        ),
        "required_skills": ["Python", "Machine Learning", "Statistics", "Pandas"],
        "preferred_skills": ["PyTorch", "NLP", "MLOps", "SQL", "Model Evaluation"],
        "posted_days_ago": 4,
    },
    {
        "id": "role-007",
        "title": "Platform / DevOps Engineer",
        "company": "Atlas Cloudworks",
        "location": "Remote (Global)",
        "remote": True,
        "level": "mid",
        "employment_type": "Full-time",
        "salary_range": "$100k - $130k",
        "category": "Infrastructure",
        "description": (
            "Improve developer experience and platform reliability. Build CI/CD pipelines, "
            "containerised workloads and observability for a multi-tenant SaaS product."
        ),
        "required_skills": ["Linux", "Docker", "CI/CD", "Cloud (AWS)"],
        "preferred_skills": ["Kubernetes", "Terraform", "Monitoring", "Security", "Git"],
        "posted_days_ago": 7,
    },
    {
        "id": "role-008",
        "title": "Associate Product Manager",
        "company": "Mosaic Learning",
        "location": "Remote (US)",
        "remote": True,
        "level": "entry",
        "employment_type": "Full-time",
        "salary_range": "$75k - $95k",
        "category": "Product",
        "description": (
            "Support discovery and delivery for a learning platform used by universities. "
            "Write clear specs, synthesise research and instrument new features with analytics."
        ),
        "required_skills": ["User Research", "Communication", "Roadmapping", "Analytics"],
        "preferred_skills": ["Product Strategy", "Agile", "SQL", "Jira"],
        "posted_days_ago": 1,
    },
    {
        "id": "role-009",
        "title": "Product Designer",
        "company": "Kite Studio",
        "location": "Remote (EU)",
        "remote": True,
        "level": "mid",
        "employment_type": "Contract",
        "salary_range": "€55k - €75k",
        "category": "Design",
        "description": (
            "Design end-to-end flows for a collaboration tool. Run lightweight research, "
            "prototype in Figma and contribute to a growing design system."
        ),
        "required_skills": ["UX Design", "Figma", "Prototyping", "User Research"],
        "preferred_skills": ["Design Systems", "Accessibility", "Usability Testing", "Visual Design"],
        "posted_days_ago": 9,
    },
    {
        "id": "role-010",
        "title": "Frontend Engineer, Design Systems",
        "company": "Orbit Commerce",
        "location": "Remote (US)",
        "remote": True,
        "level": "senior",
        "employment_type": "Full-time",
        "salary_range": "$125k - $150k",
        "category": "Engineering",
        "description": (
            "Own a shared component library used by five product teams. Balance API design, "
            "accessibility and visual quality while enabling fast product delivery."
        ),
        "required_skills": ["TypeScript", "React", "HTML/CSS", "Accessibility", "Testing"],
        "preferred_skills": ["Design Systems", "Tailwind CSS", "Performance", "Figma"],
        "posted_days_ago": 11,
    },
    {
        "id": "role-011",
        "title": "Data Engineer",
        "company": "Summit Insights",
        "location": "Hybrid - Toronto, CA",
        "remote": False,
        "level": "mid",
        "employment_type": "Full-time",
        "salary_range": "CA$95k - CA$120k",
        "category": "Data",
        "description": (
            "Build reliable batch and streaming pipelines feeding a analytics warehouse. "
            "Work with analysts to model data and improve freshness and quality."
        ),
        "required_skills": ["SQL", "Python", "PostgreSQL", "Data Analysis"],
        "preferred_skills": ["dbt", "Docker", "Cloud (AWS)", "System Design"],
        "posted_days_ago": 12,
    },
    {
        "id": "role-012",
        "title": "Junior Backend Developer",
        "company": "Mintleaf Software",
        "location": "Remote (Global)",
        "remote": True,
        "level": "entry",
        "employment_type": "Full-time",
        "salary_range": "$58k - $75k",
        "category": "Engineering",
        "description": (
            "Learn service development in a supportive team. Build REST endpoints, write tests "
            "and help maintain an event-driven billing system."
        ),
        "required_skills": ["Python", "SQL", "REST APIs", "Git"],
        "preferred_skills": ["FastAPI", "PostgreSQL", "Docker", "Testing"],
        "posted_days_ago": 2,
    },
]

LEVEL_LABELS = {"entry": "Entry level", "mid": "Mid level", "senior": "Senior"}
