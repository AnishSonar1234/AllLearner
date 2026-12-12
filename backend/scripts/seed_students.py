"""Wipe all existing application data and seed 25 realistic fake students.

Usage (from backend/):
    python -m scripts.seed_students           # wipes DB and inserts 25 students
    python -m scripts.seed_students --count 30
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from sqlalchemy import delete, func, select

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.data.skills_catalog import ROLE_CATALOG  # noqa: E402
from app.db.models import (  # noqa: E402
    CalendarEvent,
    PasswordResetToken,
    Profile,
    Resume,
    ResumeFile,
    Roadmap,
    User,
)
from app.db.session import dispose_db, get_sessionmaker, init_db  # noqa: E402
from app.services.resume_service import analyze_resume  # noqa: E402
from app.services.roadmap_service import build_roadmap  # noqa: E402

DEFAULT_PASSWORD = "StudentPass123!"

STUDENT_PROFILES: list[tuple[str, str, str, str]] = [
    ("Aarav Sharma", "Final-year CS undergrad building React apps", "Bengaluru, India", "IIT Bangalore"),
    ("Ananya Iyer", "Aspiring backend developer & Python enthusiast", "Chennai, India", "Anna University"),
    ("Rohan Verma", "Full-stack student developer focused on TypeScript", "Pune, India", "COEP Technological University"),
    ("Priya Nair", "Data analytics undergrad turning datasets into stories", "Kochi, India", "CUSAT"),
    ("Kabir Mehta", "ML student experimenting with PyTorch & NLP", "Mumbai, India", "VJTI Mumbai"),
    ("Sneha Kulkarni", "Cloud & DevOps student automating CI/CD pipelines", "Hyderabad, India", "IIIT Hyderabad"),
    ("Vikram Reddy", "Product-minded CS student exploring PM roles", "Hyderabad, India", "BITS Hyderabad"),
    ("Meera Joshi", "UX/UI design student crafting accessible interfaces", "Ahmedabad, India", "NID Ahmedabad"),
    ("Arjun Patel", "Junior frontend developer learning Next.js & testing", "Surat, India", "NIT Surat"),
    ("Divya Krishnan", "Backend engineering student working with FastAPI & SQL", "Coimbatore, India", "PSG Tech"),
    ("Siddharth Rao", "Full-stack capstone builder shipping SaaS tools", "Bengaluru, India", "RVCE Bengaluru"),
    ("Neha Gupta", "Data science senior focused on A/B testing & SQL", "Delhi, India", "DTU Delhi"),
    ("Karan Malhotra", "AI/ML graduate student researching applied NLP", "Chandigarh, India", "PEC Chandigarh"),
    ("Pooja Deshmukh", "Site reliability & Kubernetes learner", "Nagpur, India", "VNIT Nagpur"),
    ("Aditya Nair", "Associate PM aspirant with analytics background", "Thiruvananthapuram, India", "CET Trivandrum"),
    ("Riya Chatterjee", "Interaction design student building design systems", "Kolkata, India", "Jadavpur University"),
    ("Nikhil Bansal", "Frontend & accessibility advocate in final year", "Jaipur, India", "MNIT Jaipur"),
    ("Ishita Roy", "Python & PostgreSQL developer seeking backend roles", "Kolkata, India", "IIEST Shibpur"),
    ("Tarun Saxena", "Full-stack learner pairing React with Node.js", "Noida, India", "Jaypee Institute"),
    ("Kavya Menon", "Business & data analytics undergraduate", "Mangaluru, India", "NITK Surathkal"),
    ("Harsh Vardhan", "Machine learning & MLOps student contributor", "Kanpur, India", "HBTU Kanpur"),
    ("Tanvi Agarwal", "Infrastructure & Terraform enthusiast", "Lucknow, India", "IET Lucknow"),
    ("Yashwant Singh", "User research & roadmapping student lead", "Indore, India", "SGSITS Indore"),
    ("Shruti Tiwari", "Product design & Figma prototyping student", "Bhopal, India", "MANIT Bhopal"),
    ("Devansh Kapoor", "Frontend & performance optimization learner", "Gurugram, India", "NSUT Delhi"),
    ("Nandini Bose", "API design and distributed caching learner", "Durgapur, India", "NIT Durgapur"),
    ("Pranav Jain", "Full-stack open-source student contributor", "Udaipur, India", "CTAE Udaipur"),
    ("Aishwarya Pillai", "Data visualization & Power BI student", "Vadodara, India", "MSU Baroda"),
    ("Manish Tiwari", "Applied ML & scikit-learn student builder", "Varanasi, India", "IIT BHU"),
    ("Sakshi Mishra", "Docker & observability student explorer", "Patna, India", "NIT Patna"),
]


def _build_resume_text(
    full_name: str,
    email: str,
    university: str,
    role_name: str,
    skills: list[str],
    index: int,
) -> str:
    skill_line = ", ".join(skills)
    return (
        f"{full_name}\n"
        f"{email} | +91 98{10000000 + index:08d} | https://github.com/student-{index:02d}\n\n"
        f"Summary\n"
        f"Computer science student targeting {role_name} roles with hands-on project experience.\n\n"
        f"Skills\n"
        f"{skill_line}\n\n"
        f"Experience\n"
        f"Built a student campus project using {skills[0]} and {skills[min(1, len(skills) - 1)]}, "
        f"serving {150 + index * 25} active student testers and cutting response latency by {15 + (index % 25)}%.\n"
        f"Collaborated in a 4-person agile team to ship automated tests and CI checks.\n\n"
        f"Education\n"
        f"B.Tech in Computer Science, {university} (Expected 2027)\n\n"
        f"Projects\n"
        f"Developed an open-source portfolio tracker and documented architecture trade-offs.\n"
    )


async def wipe_and_seed(count: int) -> dict[str, int]:
    settings = get_settings()
    if not settings.database_configured:
        raise RuntimeError("DATABASE_URL is not configured. Set it in backend/.env.")

    await init_db()
    factory = get_sessionmaker()
    if factory is None:
        raise RuntimeError("Could not create async database sessionmaker.")
    today = date.today()
    now = datetime.now(UTC)

    async with factory() as session:
        # Delete child-to-parent explicitly so both SQLite and PostgreSQL stay clean.
        await session.execute(delete(ResumeFile))
        await session.execute(delete(Resume))
        await session.execute(delete(Roadmap))
        await session.execute(delete(CalendarEvent))
        await session.execute(delete(PasswordResetToken))
        await session.execute(delete(Profile))
        await session.execute(delete(User))
        await session.commit()

        password_hash = hash_password(DEFAULT_PASSWORD)

        for index in range(1, count + 1):
            base_name, headline, location, university = STUDENT_PROFILES[
                (index - 1) % len(STUDENT_PROFILES)
            ]
            full_name = base_name if index <= len(STUDENT_PROFILES) else f"{base_name} #{index}"
            email = f"student{index:02d}@example.com"
            role = ROLE_CATALOG[(index - 1) % len(ROLE_CATALOG)]
            role_name = role["name"]

            all_role_skills = (
                role["core_skills"] + role["advanced_skills"] + role["tools"]
            )
            # Give each student a realistic subset (4 to 7 skills).
            skill_count = 4 + (index % 4)
            skills = list(dict.fromkeys(all_role_skills[:skill_count]))

            user = User(
                email=email,
                password_hash=password_hash,
                full_name=full_name,
                is_active=True,
                last_sign_in_at=now - timedelta(days=index % 7),
            )
            session.add(user)
            await session.flush()

            profile = Profile(
                id=user.id,
                email=email,
                full_name=full_name,
                headline=headline,
                target_role=role_name,
                location=location,
                bio=f"Student at {university} preparing for {role_name} internships and entry-level roles.",
                skills=skills,
            )
            session.add(profile)
            await session.flush()

            # Create 1 or 2 resume analyses + original text file per student.
            resume_count = 2 if index % 3 == 0 else 1
            for version in range(1, resume_count + 1):
                resume_text = _build_resume_text(
                    full_name, email, university, role_name, skills, index
                )
                if version == 2:
                    resume_text += "\nCertifications\nCompleted cloud and testing micro-credential.\n"
                analysis = analyze_resume(
                    resume_text, target_role=role_name, target_skills=skills
                )
                filename = f"student_{index:02d}_resume_v{version}.txt"
                raw_bytes = resume_text.encode("utf-8")
                resume = Resume(
                    user_id=user.id,
                    filename=filename,
                    content_type="text/plain",
                    size_bytes=len(raw_bytes),
                    extracted_text=resume_text,
                    ats_score=analysis["ats_score"],
                    analysis=analysis,
                )
                session.add(resume)
                await session.flush()
                session.add(
                    ResumeFile(
                        resume_id=resume.id,
                        filename=filename,
                        content_type="text/plain",
                        size_bytes=len(raw_bytes),
                        content=raw_bytes,
                    )
                )

            # Create a learning roadmap with realistic partial progress.
            plan = build_roadmap(role_name, skills, hours_per_week=6 + (index % 7))
            stages = plan["stages"]
            if stages and stages[0]["tasks"]:
                stages[0]["tasks"][0]["completed"] = True
                if index % 2 == 0 and len(stages[0]["tasks"]) > 1:
                    stages[0]["tasks"][1]["completed"] = True
            session.add(
                Roadmap(
                    user_id=user.id,
                    target_role=plan["target_role"],
                    summary=plan["summary"],
                    items=stages,
                )
            )

            # Create 3 calendar events (past completed, upcoming learning, upcoming interview/application).
            session.add_all(
                [
                    CalendarEvent(
                        user_id=user.id,
                        title=f"Study {skills[0]} fundamentals",
                        description=f"Complete practice exercises for {role_name}",
                        event_date=today - timedelta(days=2),
                        start_time=time(18, 0),
                        end_time=time(19, 30),
                        event_type="learning",
                        reminder_minutes=30,
                        completed=True,
                    ),
                    CalendarEvent(
                        user_id=user.id,
                        title=f"Tailor resume for {role_name}",
                        description="Quantify capstone project metrics",
                        event_date=today + timedelta(days=(index % 5) + 1),
                        start_time=time(17, 0),
                        end_time=time(18, 0),
                        event_type="application",
                        reminder_minutes=60,
                        completed=False,
                    ),
                    CalendarEvent(
                        user_id=user.id,
                        title="Mock behavioral & technical interview",
                        description="Practise 4 STAR stories and 1 live problem",
                        event_date=today + timedelta(days=(index % 7) + 3),
                        start_time=time(19, 0),
                        end_time=time(20, 0),
                        event_type="interview",
                        reminder_minutes=30,
                        completed=False,
                    ),
                ]
            )

        await session.commit()

        counts = {
            "users": int((await session.scalar(select(func.count(User.id)))) or 0),
            "profiles": int((await session.scalar(select(func.count(Profile.id)))) or 0),
            "resumes": int((await session.scalar(select(func.count(Resume.id)))) or 0),
            "resume_files": int((await session.scalar(select(func.count(ResumeFile.resume_id)))) or 0),
            "roadmaps": int((await session.scalar(select(func.count(Roadmap.id)))) or 0),
            "calendar_events": int((await session.scalar(select(func.count(CalendarEvent.id)))) or 0),
        }

    await dispose_db()
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Reset DB and seed fake student accounts.")
    parser.add_argument("--count", type=int, default=25, help="Number of students to create (default: 25)")
    args = parser.parse_args()
    if args.count < 1:
        raise SystemExit("--count must be >= 1")

    counts = asyncio.run(wipe_and_seed(args.count))
    print("Database reset and seeded successfully:")
    for table, total in counts.items():
        print(f"  {table}: {total}")
    print(f"Sample credentials: student01@example.com .. student{args.count:02d}@example.com / {DEFAULT_PASSWORD}")


if __name__ == "__main__":
    main()
