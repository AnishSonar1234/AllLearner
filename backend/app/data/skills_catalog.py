"""Curated career data used by the recommendation and skill-gap engines.

This is intentionally data-driven so it can later be moved to PostgreSQL or an
external provider without changing the API contract.
"""

from __future__ import annotations


def _res(title: str, url: str, kind: str = "course") -> dict:
    return {"title": title, "url": url, "type": kind}


# Real, stable learning resources keyed by canonical skill name.
SKILL_RESOURCES: dict[str, list[dict]] = {
    "HTML/CSS": [
        _res("MDN: Learn web development", "https://developer.mozilla.org/en-US/docs/Learn"),
        _res("web.dev: Learn CSS", "https://web.dev/learn/css", "guide"),
    ],
    "JavaScript": [
        _res("The Modern JavaScript Tutorial", "https://javascript.info/"),
        _res("MDN JavaScript Guide", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide", "guide"),
    ],
    "TypeScript": [
        _res("TypeScript Handbook", "https://www.typescriptlang.org/docs/handbook/intro.html", "guide"),
        _res("Total TypeScript free tutorials", "https://www.totaltypescript.com/tutorials"),
    ],
    "React": [
        _res("React: Learn React", "https://react.dev/learn"),
        _res("React patterns and examples", "https://reactpatterns.com/", "reference"),
    ],
    "Next.js": [_res("Next.js Learn", "https://nextjs.org/learn")],
    "Vue": [_res("Vue.js Guide", "https://vuejs.org/guide/introduction.html", "guide")],
    "Angular": [_res("Angular Tutorials", "https://angular.dev/tutorials")],
    "Tailwind CSS": [_res("Tailwind CSS Docs", "https://tailwindcss.com/docs/installation", "reference")],
    "Vite": [_res("Vite Guide", "https://vite.dev/guide/", "guide")],
    "Git": [_res("Pro Git Book", "https://git-scm.com/book/en/v2", "book")],
    "Testing": [
        _res("Testing Library Docs", "https://testing-library.com/docs/", "reference"),
        _res("Vitest Guide", "https://vitest.dev/guide/", "guide"),
    ],
    "Accessibility": [_res("web.dev: Learn Accessibility", "https://web.dev/learn/accessibility")],
    "Performance": [_res("web.dev: Learn Performance", "https://web.dev/learn/performance")],
    "Node.js": [_res("Node.js Learn", "https://nodejs.org/en/learn")],
    "Express": [_res("Express Getting Started", "https://expressjs.com/en/starter/installing.html", "guide")],
    "Python": [_res("The Python Tutorial", "https://docs.python.org/3/tutorial/", "guide")],
    "FastAPI": [_res("FastAPI Tutorial", "https://fastapi.tiangolo.com/tutorial/")],
    "SQL": [
        _res("SQLBolt interactive lessons", "https://sqlbolt.com/"),
        _res("PostgreSQL Tutorial", "https://www.postgresqltutorial.com/", "guide"),
    ],
    "PostgreSQL": [_res("PostgreSQL Official Tutorial", "https://www.postgresql.org/docs/current/tutorial.html", "guide")],
    "REST APIs": [_res("MDN: HTTP overview", "https://developer.mozilla.org/en-US/docs/Web/HTTP/Overview", "guide")],
    "GraphQL": [_res("GraphQL Learn", "https://graphql.org/learn/", "guide")],
    "System Design": [
        _res("System Design Primer", "https://github.com/donnemartin/system-design-primer", "repo"),
        _res("ByteByteGo newsletter", "https://blog.bytebytego.com/", "newsletter"),
    ],
    "Authentication": [_res("OWASP Authentication Cheat Sheet", "https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html", "reference")],
    "Caching": [_res("Redis: Client-side caching", "https://redis.io/docs/latest/develop/clients/client-side-caching/", "guide")],
    "Docker": [_res("Docker Get Started", "https://docs.docker.com/get-started/")],
    "CI/CD": [_res("GitHub Actions Quickstart", "https://docs.github.com/en/actions/quickstart", "guide")],
    "Cloud (AWS)": [_res("AWS Getting Started", "https://aws.amazon.com/getting-started/")],
    "Linux": [_res("Linux Journey", "https://linuxjourney.com/")],
    "Networking": [_res("Computer Networking: A Top-Down Approach (free lectures)", "https://gaia.cs.umass.edu/kurose_ross/lectures.php", "course")],
    "Kubernetes": [_res("Kubernetes Tutorials", "https://kubernetes.io/docs/tutorials/")],
    "Terraform": [_res("HashiCorp Terraform Tutorials", "https://developer.hashicorp.com/terraform/tutorials")],
    "Monitoring": [_res("Prometheus Getting Started", "https://prometheus.io/docs/introduction/first_steps/", "guide")],
    "Security": [_res("OWASP Top 10", "https://owasp.org/www-project-top-ten/", "reference")],
    "Excel": [_res("Excel video training", "https://support.microsoft.com/en-us/office/excel-video-training-9bc05390-e94c-46af-a5b3-d7c22f6990bb", "course")],
    "Data Analysis": [_res("Google Data Analytics foundations", "https://www.coursera.org/professional-certificates/google-data-analytics", "course")],
    "Data Visualization": [_res("Data Visualization Catalogue", "https://datavizcatalogue.com/", "reference")],
    "Statistics": [_res("Khan Academy: Statistics and probability", "https://www.khanacademy.org/math/statistics-probability", "course")],
    "Pandas": [_res("pandas User Guide", "https://pandas.pydata.org/docs/user_guide/index.html", "guide")],
    "A/B Testing": [_res("Trustworthy Online Controlled Experiments", "https://experimentguide.com/", "book")],
    "Storytelling": [_res("Storytelling with Data blog", "https://www.storytellingwithdata.com/blog", "blog")],
    "Tableau": [_res("Tableau Free Training Videos", "https://www.tableau.com/learn/training/20201", "course")],
    "Power BI": [_res("Microsoft Learn: Power BI", "https://learn.microsoft.com/en-us/training/powerplatform/power-bi", "course")],
    "dbt": [_res("dbt Learn", "https://learn.getdbt.com/")],
    "Machine Learning": [_res("Google Machine Learning Crash Course", "https://developers.google.com/machine-learning/crash-course", "course")],
    "scikit-learn": [_res("scikit-learn User Guide", "https://scikit-learn.org/stable/user_guide.html", "guide")],
    "PyTorch": [_res("PyTorch Tutorials", "https://pytorch.org/tutorials/")],
    "NLP": [_res("Hugging Face NLP Course", "https://huggingface.co/learn/nlp-course")],
    "Model Evaluation": [_res("Google: Model evaluation metrics", "https://developers.google.com/machine-learning/crash-course/classification/accuracy-precision-recall", "guide")],
    "MLOps": [_res("MLflow Documentation", "https://mlflow.org/docs/latest/index.html", "reference")],
    "Jupyter": [_res("Jupyter Notebook Basics", "https://jupyter-notebook.readthedocs.io/en/stable/notebook.html", "guide")],
    "Product Strategy": [_res("Product strategy essentials", "https://www.productplan.com/learn/product-strategy/", "guide")],
    "User Research": [_res("Nielsen Norman Group: User research", "https://www.nngroup.com/articles/which-ux-research-methods/", "reference")],
    "Roadmapping": [_res("Product roadmaps guide", "https://www.atlassian.com/agile/product-management/product-roadmaps", "guide")],
    "Analytics": [_res("Google Analytics Academy", "https://analytics.google.com/analytics/academy/", "course")],
    "Communication": [_res("Crucial Conversations summary", "https://www.cruciallearning.com/crucial-conversations-for-mastering-dialogue/", "guide")],
    "Stakeholder Management": [_res("Stakeholder management guide", "https://www.atlassian.com/agile/product-management/stakeholder-management", "guide")],
    "Agile": [_res("What is Scrum?", "https://www.scrum.org/resources/what-scrum-module", "guide")],
    "Go-to-Market": [_res("Product marketing guide", "https://www.productplan.com/learn/product-marketing/", "guide")],
    "UX Design": [_res("Interaction Design Foundation: UX design", "https://www.interaction-design.org/literature/topics/ux-design", "guide")],
    "Figma": [_res("Figma Learn", "https://help.figma.com/hc/en-us/categories/360002051613-Getting-started", "guide")],
    "Prototyping": [_res("Figma prototyping guide", "https://help.figma.com/hc/en-us/articles/360040314193-Guide-to-prototyping-in-Figma", "guide")],
    "Visual Design": [_res("Refactoring UI", "https://www.refactoringui.com/", "book")],
    "Design Systems": [_res("Design Systems Handbook", "https://www.designbetter.co/design-systems-handbook", "book")],
    "Usability Testing": [_res("NN/g usability testing 101", "https://www.nngroup.com/articles/usability-testing-101/", "guide")],
    "Interaction Design": [_res("Interaction Design Foundation library", "https://www.interaction-design.org/literature", "reference")],
    "Redis": [_res("Redis Docs", "https://redis.io/docs/latest/", "reference")],
    "Jira": [_res("Jira getting started", "https://www.atlassian.com/software/jira/guides/getting-started/overview", "guide")],
    "Notion": [_res("Notion help center", "https://www.notion.com/help", "reference")],
    "Maze": [_res("Maze academy", "https://maze.co/collections/", "course")],
}

ROLE_CATALOG: list[dict] = [
    {
        "slug": "frontend-developer",
        "name": "Frontend Developer",
        "description": "Build accessible, responsive interfaces and turn product ideas into polished web experiences.",
        "core_skills": ["HTML/CSS", "JavaScript", "TypeScript", "React", "Git"],
        "advanced_skills": ["Next.js", "Testing", "Accessibility", "Performance"],
        "tools": ["Tailwind CSS", "Vite", "Figma"],
    },
    {
        "slug": "backend-developer",
        "name": "Backend Developer",
        "description": "Design APIs, model data and build reliable services that power products at scale.",
        "core_skills": ["Python", "FastAPI", "SQL", "PostgreSQL", "REST APIs"],
        "advanced_skills": ["System Design", "Testing", "Authentication", "Caching"],
        "tools": ["Docker", "Redis", "Git", "CI/CD"],
    },
    {
        "slug": "full-stack-developer",
        "name": "Full-Stack Developer",
        "description": "Own features end-to-end, from database models and APIs to delightful interfaces.",
        "core_skills": ["JavaScript", "TypeScript", "React", "Node.js", "SQL"],
        "advanced_skills": ["Next.js", "REST APIs", "System Design", "Testing"],
        "tools": ["Git", "Docker", "PostgreSQL"],
    },
    {
        "slug": "data-analyst",
        "name": "Data Analyst",
        "description": "Turn raw data into decisions with SQL, dashboards and clear business storytelling.",
        "core_skills": ["SQL", "Excel", "Data Analysis", "Statistics", "Data Visualization"],
        "advanced_skills": ["Python", "Pandas", "A/B Testing", "Storytelling"],
        "tools": ["Tableau", "Power BI", "dbt"],
    },
    {
        "slug": "ml-engineer",
        "name": "Data Scientist / ML Engineer",
        "description": "Build, evaluate and deploy machine learning systems that solve real problems.",
        "core_skills": ["Python", "Statistics", "Machine Learning", "Pandas", "SQL"],
        "advanced_skills": ["scikit-learn", "PyTorch", "NLP", "Model Evaluation"],
        "tools": ["Jupyter", "Git", "MLOps"],
    },
    {
        "slug": "devops-engineer",
        "name": "DevOps Engineer",
        "description": "Automate delivery, operate cloud infrastructure and keep production healthy.",
        "core_skills": ["Linux", "Docker", "CI/CD", "Cloud (AWS)", "Networking"],
        "advanced_skills": ["Kubernetes", "Terraform", "Monitoring", "Security"],
        "tools": ["Git", "Monitoring", "Kubernetes"],
    },
    {
        "slug": "product-manager",
        "name": "Product Manager",
        "description": "Discover user needs, prioritise opportunities and guide teams toward measurable outcomes.",
        "core_skills": ["Product Strategy", "User Research", "Roadmapping", "Analytics", "Communication"],
        "advanced_skills": ["A/B Testing", "Stakeholder Management", "Agile", "Go-to-Market"],
        "tools": ["Jira", "Figma", "SQL"],
    },
    {
        "slug": "ux-ui-designer",
        "name": "UX/UI Designer",
        "description": "Design usable, beautiful product experiences grounded in research and systems thinking.",
        "core_skills": ["UX Design", "Figma", "User Research", "Prototyping", "Visual Design"],
        "advanced_skills": ["Design Systems", "Accessibility", "Usability Testing", "Interaction Design"],
        "tools": ["Figma", "Maze", "Notion"],
    },
]

ROLE_BY_SLUG = {role["slug"]: role for role in ROLE_CATALOG}
ROLE_BY_NAME = {role["name"].lower(): role for role in ROLE_CATALOG}

SKILL_ALIASES: dict[str, str] = {
    "js": "JavaScript",
    "javascript": "JavaScript",
    "ts": "TypeScript",
    "typescript": "TypeScript",
    "reactjs": "React",
    "react.js": "React",
    "react": "React",
    "nextjs": "Next.js",
    "next": "Next.js",
    "node": "Node.js",
    "nodejs": "Node.js",
    "node.js": "Node.js",
    "html": "HTML/CSS",
    "css": "HTML/CSS",
    "html5": "HTML/CSS",
    "css3": "HTML/CSS",
    "html/css": "HTML/CSS",
    "tailwind": "Tailwind CSS",
    "tailwindcss": "Tailwind CSS",
    "git/github": "Git",
    "github": "Git",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "sql": "SQL",
    "py": "Python",
    "python3": "Python",
    "fast api": "FastAPI",
    "rest": "REST APIs",
    "rest api": "REST APIs",
    "api design": "REST APIs",
    "ci cd": "CI/CD",
    "cicd": "CI/CD",
    "aws": "Cloud (AWS)",
    "amazon web services": "Cloud (AWS)",
    "gcp": "Cloud (AWS)",
    "docker": "Docker",
    "k8s": "Kubernetes",
    "ml": "Machine Learning",
    "machine learning": "Machine Learning",
    "sklearn": "scikit-learn",
    "scikit learn": "scikit-learn",
    "pytorch": "PyTorch",
    "nlp": "NLP",
    "data analysis": "Data Analysis",
    "data analytics": "Data Analysis",
    "data visualization": "Data Visualization",
    "dataviz": "Data Visualization",
    "stats": "Statistics",
    "a/b testing": "A/B Testing",
    "ab testing": "A/B Testing",
    "product": "Product Strategy",
    "product strategy": "Product Strategy",
    "user research": "User Research",
    "ux": "UX Design",
    "ux design": "UX Design",
    "ui design": "Visual Design",
    "figma": "Figma",
    "design systems": "Design Systems",
    "accessibility": "Accessibility",
    "a11y": "Accessibility",
    "testing": "Testing",
    "unit testing": "Testing",
    "system design": "System Design",
    "linux": "Linux",
    "excel": "Excel",
    "tableau": "Tableau",
    "power bi": "Power BI",
    "powerbi": "Power BI",
    "pandas": "Pandas",
    "jupyter": "Jupyter",
    "agile": "Agile",
    "scrum": "Agile",
    "jira": "Jira",
}


def normalize_skill(raw: str) -> str | None:
    """Return the canonical skill name for a raw user-entered value."""
    if not raw or not raw.strip():
        return None
    cleaned = " ".join(raw.strip().split())
    key = cleaned.lower().replace("-", " ").strip()
    if key in SKILL_ALIASES:
        return SKILL_ALIASES[key]
    for canonical in set(SKILL_ALIASES.values()) | set(SKILL_RESOURCES):
        if canonical.lower() == key:
            return canonical
    return None


def canonicalize_skills(raw_skills: list[str] | None) -> list[str]:
    """Normalize, de-duplicate and preserve the first-seen ordering."""
    result: list[str] = []
    seen: set[str] = set()
    for raw in raw_skills or []:
        canonical = normalize_skill(raw)
        if canonical and canonical.lower() not in seen:
            seen.add(canonical.lower())
            result.append(canonical)
    return result
