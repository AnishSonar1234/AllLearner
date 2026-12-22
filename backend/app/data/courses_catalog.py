"""Verified learning resource and course catalog for the Week 5 learning planner.

Only real, official, stable URLs are included. AI-generated plans must resolve
course recommendations exclusively from this catalog stored in `public.courses`
so no courses or links are ever invented.
"""

from __future__ import annotations

from app.data.skills_catalog import SKILL_RESOURCES


def _c(
    skill: str,
    title: str,
    provider: str,
    resource_type: str,
    url: str,
    difficulty: str = "beginner",
    estimated_hours: int = 4,
    description: str = "",
    tags: list[str] | None = None,
    is_free: bool = True,
) -> dict:
    return {
        "skill": skill,
        "title": title,
        "provider": provider,
        "resource_type": resource_type,
        "url": url,
        "difficulty": difficulty,
        "estimated_hours": estimated_hours,
        "is_free": is_free,
        "verified": True,
        "description": description,
        "tags": tags or [skill.lower(), resource_type],
    }


def _map_legacy_type(kind: str) -> str:
    mapping = {
        "guide": "docs",
        "reference": "docs",
        "book": "tutorial",
        "blog": "tutorial",
        "newsletter": "tutorial",
        "repo": "project",
        "course": "course",
    }
    return mapping.get(kind.lower(), "docs")


def _infer_provider(url: str) -> str:
    host = url.split("//", 1)[-1].split("/", 1)[0].lower()
    if host.startswith("www."):
        host = host[4:]
    overrides = {
        "developer.mozilla.org": "MDN Web Docs",
        "docs.python.org": "Python Software Foundation",
        "fastapi.tiangolo.com": "FastAPI Official",
        "react.dev": "React Official",
        "www.typescriptlang.org": "TypeScript Official",
        "typescriptlang.org": "TypeScript Official",
        "docs.docker.com": "Docker Official",
        "kubernetes.io": "Kubernetes Official",
        "postgresql.org": "PostgreSQL Official",
        "postgresqltutorial.com": "PostgreSQL Tutorial",
        "redis.io": "Redis Official",
        "docs.github.com": "GitHub Docs",
        "github.com": "GitHub Open Source",
        "developers.google.com": "Google Developers",
        "learn.microsoft.com": "Microsoft Learn",
        "huggingface.co": "Hugging Face",
        "khanacademy.org": "Khan Academy",
        "coursera.org": "Coursera",
        "sqlbolt.com": "SQLBolt",
        "web.dev": "Google web.dev",
        "aws.amazon.com": "AWS",
        "developer.hashicorp.com": "HashiCorp",
        "prometheus.io": "Prometheus",
        "owasp.org": "OWASP",
        "cheatsheetseries.owasp.org": "OWASP",
        "scikit-learn.org": "scikit-learn",
        "pytorch.org": "PyTorch",
        "pandas.pydata.org": "pandas",
        "mlflow.org": "MLflow",
        "nextjs.org": "Vercel / Next.js",
        "nodejs.org": "Node.js Foundation",
        "expressjs.com": "Express.js",
        "graphql.org": "GraphQL Foundation",
        "git-scm.com": "Git SCM",
        "linuxjourney.com": "Linux Journey",
        "javascript.info": "JavaScript.info",
        "totaltypescript.com": "Total TypeScript",
        "testing-library.com": "Testing Library",
        "vitest.dev": "Vitest",
        "learn.getdbt.com": "dbt Labs",
        "help.figma.com": "Figma",
        "nngroup.com": "Nielsen Norman Group",
        "atlassian.com": "Atlassian",
        "youtube.com": "YouTube",
        "freecodecamp.org": "freeCodeCamp",
        "cs50.harvard.edu": "Harvard CS50",
        "fullstackopen.com": "University of Helsinki",
    }
    return overrides.get(host, host)


# Extra verified free courses, official YouTube channels, tutorials, and practical project hubs.
CURATED_VERIFIED_COURSES: list[dict] = [
    # Python & Backend
    _c(
        "Python",
        "CS50's Introduction to Programming with Python (CS50P)",
        "Harvard CS50",
        "course",
        "https://cs50.harvard.edu/python/",
        "beginner",
        18,
        "Free self-paced Python course with hands-on problem sets and final project.",
        ["python", "course", "free", "projects"],
    ),
    _c(
        "Python",
        "freeCodeCamp YouTube: Python & Backend Engineering Channels",
        "YouTube / freeCodeCamp",
        "youtube",
        "https://www.youtube.com/@freecodecamp",
        "beginner",
        6,
        "Official freeCodeCamp YouTube channel featuring full-length Python, SQL, and API courses.",
        ["python", "youtube", "free"],
    ),
    _c(
        "Python",
        "Real Python Tutorials",
        "Real Python",
        "tutorial",
        "https://realpython.com/",
        "intermediate",
        6,
        "Practical step-by-step Python guides covering testing, typing, async, and APIs.",
        ["python", "tutorial"],
    ),
    _c(
        "FastAPI",
        "FastAPI Official User Guide & Build Tutorial",
        "FastAPI Official",
        "project",
        "https://fastapi.tiangolo.com/tutorial/sql-databases/",
        "intermediate",
        5,
        "Build a complete database-backed REST API using FastAPI and SQLAlchemy.",
        ["fastapi", "sqlalchemy", "project", "api"],
    ),
    _c(
        "FastAPI",
        "ArjanCodes YouTube: Software Design & Python APIs",
        "YouTube / ArjanCodes",
        "youtube",
        "https://www.youtube.com/@ArjanCodes",
        "intermediate",
        4,
        "Official YouTube channel covering clean Python architecture, typing, and FastAPI patterns.",
        ["fastapi", "python", "youtube"],
    ),
    _c(
        "SQL",
        "CS50's Introduction to Databases with SQL (CS50 SQL)",
        "Harvard CS50",
        "course",
        "https://cs50.harvard.edu/sql/",
        "beginner",
        12,
        "Free database course covering querying, schema design, indexing, and optimization.",
        ["sql", "postgresql", "course", "free"],
    ),
    _c(
        "PostgreSQL",
        "PostgreSQL Exercises (Interactive Practice)",
        "PGExercises",
        "project",
        "https://pgexercises.com/",
        "intermediate",
        5,
        "Hands-on interactive PostgreSQL query exercises covering joins, aggregates, and windows.",
        ["postgresql", "sql", "project", "practice"],
    ),
    _c(
        "REST APIs",
        "MDN Web Docs: Fetching Data & Working with Web APIs",
        "MDN Web Docs",
        "tutorial",
        "https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Client-side_APIs",
        "beginner",
        3,
        "Practical web API tutorial covering HTTP requests, JSON payloads, and status codes.",
        ["rest apis", "http", "tutorial"],
    ),
    _c(
        "System Design",
        "ByteByteGo YouTube: System Design Concepts",
        "YouTube / ByteByteGo",
        "youtube",
        "https://www.youtube.com/@ByteByteGo",
        "intermediate",
        4,
        "Visual explanations of caching, load balancing, databases, and distributed systems.",
        ["system design", "youtube", "architecture"],
    ),
    # Frontend & Full-Stack
    _c(
        "JavaScript",
        "Full Stack Open: Modern Web Development",
        "University of Helsinki",
        "course",
        "https://fullstackopen.com/en/",
        "intermediate",
        24,
        "Free university course covering React, TypeScript, Node.js, REST, GraphQL, and testing.",
        ["javascript", "react", "typescript", "node.js", "course", "free"],
    ),
    _c(
        "React",
        "React Official Tutorial: Build a Tic-Tac-Toe Game",
        "React Official",
        "project",
        "https://react.dev/learn/tutorial-tic-tac-toe",
        "beginner",
        3,
        "Hands-on interactive React project covering state, props, immutability, and composition.",
        ["react", "project", "frontend"],
    ),
    _c(
        "TypeScript",
        "TypeScript for JavaScript Programmers",
        "TypeScript Official",
        "tutorial",
        "https://www.typescriptlang.org/docs/handbook/typescript-in-5-minutes.html",
        "beginner",
        2,
        "Concise official guide to types, interfaces, unions, and generics.",
        ["typescript", "tutorial"],
    ),
    _c(
        "HTML/CSS",
        "freeCodeCamp Responsive Web Design Certification",
        "freeCodeCamp",
        "course",
        "https://www.freecodecamp.org/learn/2022/responsive-web-design/",
        "beginner",
        20,
        "Free project-based HTML, CSS, flexbox, grid, and accessibility certification.",
        ["html/css", "course", "free", "project"],
    ),
    # DevOps & Cloud
    _c(
        "Docker",
        "TechWorld with Nana YouTube: Docker & DevOps",
        "YouTube / TechWorld with Nana",
        "youtube",
        "https://www.youtube.com/@TechWorldwithNana",
        "beginner",
        5,
        "Official YouTube channel covering Docker, Kubernetes, CI/CD pipelines, and Terraform.",
        ["docker", "kubernetes", "ci/cd", "youtube"],
    ),
    _c(
        "Docker",
        "Docker Official Hands-On Workshop",
        "Docker Official",
        "project",
        "https://docs.docker.com/get-started/workshop/",
        "beginner",
        4,
        "Containerize a real web app with Dockerfiles, volumes, networks, and Docker Compose.",
        ["docker", "project", "devops"],
    ),
    _c(
        "Git",
        "Learn Git Branching (Interactive)",
        "Learn Git Branching",
        "project",
        "https://learngitbranching.js.org/",
        "beginner",
        3,
        "Interactive visual sandbox to master branching, rebasing, merging, and cherry-picking.",
        ["git", "project", "practice"],
    ),
    _c(
        "CI/CD",
        "GitHub Skills: Interactive GitHub Actions Courses",
        "GitHub",
        "course",
        "https://skills.github.com/",
        "beginner",
        4,
        "Free interactive GitHub repository exercises for Git, Pull Requests, and Actions CI/CD.",
        ["ci/cd", "git", "course", "project"],
    ),
    _c(
        "Cloud (AWS)",
        "AWS Skill Builder (Free Digital Training)",
        "AWS",
        "course",
        "https://skillbuilder.aws/",
        "beginner",
        8,
        "Official AWS learning library with free foundational cloud courses and exam prep.",
        ["cloud (aws)", "course", "free"],
    ),
    # Data & AI / ML
    _c(
        "Machine Learning",
        "StatQuest with Josh Starmer (YouTube)",
        "YouTube / StatQuest",
        "youtube",
        "https://www.youtube.com/@statquest",
        "beginner",
        5,
        "Clear visual explanations of statistics, regression, trees, neural networks, and metrics.",
        ["machine learning", "statistics", "youtube"],
    ),
    _c(
        "Machine Learning",
        "3Blue1Brown YouTube: Linear Algebra & Neural Networks",
        "YouTube / 3Blue1Brown",
        "youtube",
        "https://www.youtube.com/@3blue1brown",
        "intermediate",
        5,
        "Intuitive mathematical visualizations for embeddings, gradients, and transformers.",
        ["machine learning", "pytorch", "nlp", "youtube"],
    ),
    _c(
        "Machine Learning",
        "Kaggle Learn: Free Micro-Courses & Datasets",
        "Kaggle",
        "project",
        "https://www.kaggle.com/learn",
        "beginner",
        8,
        "Hands-on notebooks for Python, Pandas, SQL, ML, and real dataset portfolio projects.",
        ["machine learning", "pandas", "data analysis", "project", "course"],
    ),
    _c(
        "Statistics",
        "Harvard CS50 / StatQuest Statistics Practice",
        "YouTube / Khan Academy",
        "youtube",
        "https://www.youtube.com/@khanacademy",
        "beginner",
        4,
        "Official Khan Academy YouTube channel for probability, distributions, and hypothesis testing.",
        ["statistics", "youtube", "math"],
    ),
    _c(
        "Data Analysis",
        "freeCodeCamp Data Analysis with Python",
        "freeCodeCamp",
        "course",
        "https://www.freecodecamp.org/learn/data-analysis-with-python/",
        "beginner",
        15,
        "Free course with five practical projects using NumPy, Pandas, Matplotlib, and Seaborn.",
        ["data analysis", "pandas", "python", "course", "project"],
    ),
    # Product & Design
    _c(
        "UX Design",
        "Laws of UX (Design Principles Reference)",
        "Laws of UX",
        "tutorial",
        "https://lawsofux.com/",
        "beginner",
        2,
        "Concise collection of psychological principles for building usable interfaces.",
        ["ux design", "interaction design", "tutorial"],
    ),
    _c(
        "Accessibility",
        "W3C Web Accessibility Initiative Tutorials",
        "W3C WAI",
        "tutorial",
        "https://www.w3.org/WAI/tutorials/",
        "intermediate",
        3,
        "Official tutorials on accessible forms, tables, menus, images, and page structure.",
        ["accessibility", "tutorial", "frontend"],
    ),
]


def build_verified_course_seed() -> list[dict]:
    """Return de-duplicated verified courses combining SKILL_RESOURCES + curated entries."""
    seen_urls: set[str] = set()
    items: list[dict] = []

    for entry in CURATED_VERIFIED_COURSES:
        url = entry["url"].strip()
        if url in seen_urls:
            continue
        seen_urls.add(url)
        items.append(dict(entry))

    for skill, resources in SKILL_RESOURCES.items():
        for res in resources:
            url = str(res.get("url") or "").strip()
            title = str(res.get("title") or "").strip()
            if not url or not title or url in seen_urls:
                continue
            seen_urls.add(url)
            rtype = _map_legacy_type(str(res.get("type") or "guide"))
            items.append(
                _c(
                    skill=skill,
                    title=title,
                    provider=_infer_provider(url),
                    resource_type=rtype,
                    url=url,
                    difficulty="beginner" if rtype in {"docs", "tutorial"} else "intermediate",
                    estimated_hours=4 if rtype == "course" else 2,
                    description=f"Verified {rtype} resource for learning {skill}.",
                    tags=[skill.lower(), rtype],
                    is_free=True,
                )
            )

    return items
