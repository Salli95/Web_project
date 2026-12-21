"""Idempotent startup seed for Docker and fresh databases (FR-08, SEC-11).

Unlike seed.sql / seed_users.py (which TRUNCATE tables), this script only
inserts starter data when missing, so restarts preserve existing data and
never create duplicate rows or duplicate video files.

The bundled clip in seed/sample.mp4 is a six-second H.264 test pattern.
"""

from pathlib import Path
import shutil
import uuid

from sqlalchemy import select

from config import settings
from db import SessionLocal
from models import (
    Course,
    Enrollment,
    Lesson,
    LessonProgress,
    Student,
    User,
)
from security import password_hash
from seed_users import USERS

SAMPLE_VIDEO_PATH = Path(__file__).resolve().parent / "seed" / "sample.mp4"
SEED_VIDEO_NAMESPACE = uuid.UUID("6f9619ff-8b86-d011-b42d-00cf4fc964ff")

COURSES = [
    {
        "id": "modern-frontend",
        "title": "Modern Frontend: React & Next.js",
        "description": "React 19, Server Components, App Router, forms, and accessible UI states.",
        "credits": 5,
        "is_elective": False,
        "likes": 24,
        "level": "intermediate",
    },
    {
        "id": "backend-fastapi",
        "title": "Backend Foundations: FastAPI",
        "description": "Building typed REST APIs in Python with FastAPI, Pydantic v2, and dependency injection.",
        "credits": 5,
        "is_elective": False,
        "likes": 19,
        "level": "beginner",
    },
    {
        "id": "databases-postgresql",
        "title": "Relational Databases: PostgreSQL",
        "description": "Schema design, constraints, indexes, SQLAlchemy 2.x, and Alembic migrations.",
        "credits": 5,
        "is_elective": False,
        "likes": 15,
        "level": "intermediate",
    },
    {
        "id": "api-design",
        "title": "API Design: REST vs GraphQL",
        "description": "Comparing REST and GraphQL with Strawberry, DataLoader, and Problem Details errors.",
        "credits": 4,
        "is_elective": True,
        "likes": 11,
        "level": "advanced",
    },
    {
        "id": "web-security",
        "title": "Web Security Essentials",
        "description": "JWT authentication, Argon2id hashing, XSS, CSRF, CORS, and SQL injection defense.",
        "credits": 4,
        "is_elective": False,
        "likes": 21,
        "level": "intermediate",
    },
    {
        "id": "ai-integration",
        "title": "AI and LLM Integration",
        "description": "Semantic search, embeddings, structured recommendations, and RAG with OpenAI API.",
        "credits": 5,
        "is_elective": True,
        "likes": 32,
        "level": "advanced",
    },
    {
        "id": "html-css-basics",
        "title": "Web Markup and Responsive Styling",
        "description": "Semantic HTML, Flexbox, Grid, mobile layouts, keyboard navigation, and accessibility.",
        "credits": 3,
        "is_elective": False,
        "likes": 14,
        "level": "beginner",
    },
    {
        "id": "typescript-fundamentals",
        "title": "TypeScript for Application Developers",
        "description": "Strict mode, generics, discriminated unions, and safe client-server contracts.",
        "credits": 4,
        "is_elective": False,
        "likes": 18,
        "level": "beginner",
    },
    {
        "id": "docker-deployment",
        "title": "Containers and Production Deployment",
        "description": "Multi-stage Dockerfiles, Compose healthchecks, persistent volumes, and HTTPS hosting.",
        "credits": 4,
        "is_elective": True,
        "likes": 16,
        "level": "intermediate",
    },
    {
        "id": "realtime-websockets",
        "title": "Real-Time Apps with WebSockets",
        "description": "One-time tickets, broadcasting events, reconnection backoff, and cross-site safety.",
        "credits": 3,
        "is_elective": True,
        "likes": 13,
        "level": "intermediate",
    },
    {
        "id": "software-testing-qa",
        "title": "Automated API Testing and CI",
        "description": "End-to-end verification scripts with httpx, negative test matrices, and GitHub Actions.",
        "credits": 4,
        "is_elective": True,
        "likes": 10,
        "level": "beginner",
    },
    {
        "id": "distributed-systems",
        "title": "Scaling Web Backends",
        "description": "Caching, Redis Pub/Sub, PostgreSQL LISTEN/NOTIFY, rate limiting, and object storage.",
        "credits": 5,
        "is_elective": True,
        "likes": 22,
        "level": "advanced",
    },
]

STUDENTS = [
    ("Aigerim Sadykova", "aigerim@example.com"),
    ("Daniyar Bekov", "daniyar@example.com"),
    ("Asel Omarova", "asel@example.com"),
    ("Timur Alimov", "timur@example.com"),
    ("Madina Serikova", "madina@example.com"),
    ("Arman Nurlanov", "arman@example.com"),
    ("Kamila Tolegen", "kamila@example.com"),
    ("Nurlan Kassymov", "nurlan@example.com"),
]

# (course_id, student_email)
ENROLLMENTS = [
    ("modern-frontend", "aigerim@example.com"),
    ("backend-fastapi", "aigerim@example.com"),
    ("ai-integration", "aigerim@example.com"),
    ("modern-frontend", "daniyar@example.com"),
    ("backend-fastapi", "daniyar@example.com"),
    ("databases-postgresql", "daniyar@example.com"),
    ("ai-integration", "asel@example.com"),
    ("web-security", "timur@example.com"),
    ("docker-deployment", "madina@example.com"),
    ("html-css-basics", "arman@example.com"),
    ("typescript-fundamentals", "kamila@example.com"),
    ("realtime-websockets", "nurlan@example.com"),
]

# 3 courses with 3-4 lessons each (10 total); each course has 1 preview lesson.
# (course_id, position, title, description, duration_seconds, is_preview)
LESSONS = [
    (
        "modern-frontend",
        1,
        "Introduction to App Router",
        "Overview of routing, layouts, and server-first rendering in Next.js 16.",
        180,
        True,
    ),
    (
        "modern-frontend",
        2,
        "Server vs Client Components",
        "When to stay on the server and when to opt in with use client.",
        300,
        False,
    ),
    (
        "modern-frontend",
        3,
        "Forms and Server Actions",
        "Handling mutations securely through httpOnly session cookies.",
        360,
        False,
    ),
    (
        "modern-frontend",
        4,
        "Loading, Error, and Empty States",
        "Building resilient UI boundaries for slow or unavailable APIs.",
        240,
        False,
    ),
    (
        "backend-fastapi",
        1,
        "Your First Typed Endpoint",
        "Defining request and response schemas with Pydantic v2.",
        210,
        True,
    ),
    (
        "backend-fastapi",
        2,
        "Dependency Injection and Sessions",
        "Sharing database sessions and auth guards cleanly across routes.",
        270,
        False,
    ),
    (
        "backend-fastapi",
        3,
        "Problem Details Error Handling",
        "Returning consistent RFC 9457 JSON errors across REST endpoints.",
        240,
        False,
    ),
    (
        "databases-postgresql",
        1,
        "Schema Design and Constraints",
        "Enforcing CHECK, UNIQUE, and foreign key invariants in PostgreSQL.",
        300,
        True,
    ),
    (
        "databases-postgresql",
        2,
        "Indexes and Query Plans",
        "Speeding up catalog filters and avoiding N+1 query patterns.",
        330,
        False,
    ),
    (
        "databases-postgresql",
        3,
        "Safe Migrations with Alembic",
        "Versioning schema changes and verifying model parity with alembic check.",
        270,
        False,
    ),
]

# Partial progress for one demo student (aigerim@example.com in modern-frontend).
# (student_email, course_id, lesson_position)
DEMO_PROGRESS = [
    ("aigerim@example.com", "modern-frontend", 1),
    ("aigerim@example.com", "modern-frontend", 2),
]


def _seed_video_file(course_id: str, position: int) -> tuple[str, str, int] | None:
    if not SAMPLE_VIDEO_PATH.exists():
        return None
    video_dir = Path(settings.video_dir)
    video_dir.mkdir(parents=True, exist_ok=True)
    video_key = f"{uuid.uuid5(SEED_VIDEO_NAMESPACE, f'{course_id}:{position}')}.mp4"
    dest = video_dir / video_key
    if not dest.exists():
        shutil.copy2(SAMPLE_VIDEO_PATH, dest)
    return video_key, "mp4", dest.stat().st_size


def _seed_catalog(db) -> None:
    existing_courses = set(db.scalars(select(Course.id)).all())
    added_courses = 0
    for item in COURSES:
        if item["id"] not in existing_courses:
            db.add(Course(**item))
            added_courses += 1

    if settings.is_production:
        db.flush()
        return

    existing_students = {
        s.email: s for s in db.scalars(select(Student)).all()
    }
    added_students = 0
    for name, email in STUDENTS:
        normalized = email.lower()
        if normalized not in existing_students:
            student = Student(name=name, email=normalized)
            db.add(student)
            existing_students[normalized] = student
            added_students += 1

    db.flush()

    existing_enrollments = set(
        db.execute(select(Enrollment.course_id, Enrollment.student_id)).all()
    )
    added_enrollments = 0
    for course_id, email in ENROLLMENTS:
        student = existing_students.get(email.lower())
        if student is None:
            continue
        pair = (course_id, student.id)
        if pair not in existing_enrollments:
            db.add(Enrollment(course_id=course_id, student_id=student.id))
            existing_enrollments.add(pair)
            added_enrollments += 1

    if added_courses or added_students or added_enrollments:
        print(
            f"seeded catalog: +{added_courses} courses, "
            f"+{added_students} students, +{added_enrollments} enrollments"
        )
    else:
        print("catalog seed skipped (data already exists)")


def _seed_lessons_and_progress(db) -> None:
    if not SAMPLE_VIDEO_PATH.exists():
        print(
            f"WARNING: {SAMPLE_VIDEO_PATH} not found; demo lessons will be seeded "
            "as drafts without video until sample.mp4 is added (FR-08)."
        )

    existing_lessons = {
        (lesson.course_id, lesson.position): lesson
        for lesson in db.scalars(select(Lesson)).all()
    }
    added_lessons = 0
    attached_videos = 0

    for course_id, position, title, description, duration_seconds, is_preview in LESSONS:
        key = (course_id, position)
        lesson = existing_lessons.get(key)
        if lesson is None:
            video_meta = _seed_video_file(course_id, position)
            lesson = Lesson(
                course_id=course_id,
                position=position,
                title=title,
                description=description,
                duration_seconds=duration_seconds,
                is_preview=is_preview,
                video_key=video_meta[0] if video_meta else None,
                video_type=video_meta[1] if video_meta else None,
                video_size=video_meta[2] if video_meta else None,
            )
            db.add(lesson)
            existing_lessons[key] = lesson
            added_lessons += 1
            if video_meta:
                attached_videos += 1
        elif lesson.video_key is None:
            video_meta = _seed_video_file(course_id, position)
            if video_meta is not None:
                lesson.video_key, lesson.video_type, lesson.video_size = video_meta
                attached_videos += 1

    db.flush()

    if settings.is_production:
        return

    student_by_email = {
        s.email: s.id for s in db.scalars(select(Student)).all()
    }
    existing_progress = set(
        db.execute(
            select(LessonProgress.student_id, LessonProgress.lesson_id)
        ).all()
    )
    added_progress = 0
    for email, course_id, position in DEMO_PROGRESS:
        student_id = student_by_email.get(email.lower())
        lesson = existing_lessons.get((course_id, position))
        if student_id is None or lesson is None or lesson.video_key is None:
            continue
        pair = (student_id, lesson.id)
        if pair not in existing_progress:
            db.add(LessonProgress(student_id=student_id, lesson_id=lesson.id))
            existing_progress.add(pair)
            added_progress += 1

    if added_lessons or attached_videos or added_progress:
        print(
            f"seeded lessons: +{added_lessons} lessons, "
            f"+{attached_videos} demo videos, +{added_progress} progress rows"
        )
    else:
        print("lessons seed skipped (data already exists)")


def _seed_users(db) -> None:
    if settings.is_production:
        demo_addresses = [row[0] for row in USERS]
        if settings.admin_email.strip().lower() in demo_addresses or any(
            settings.admin_password == row[3] for row in USERS
        ):
            raise RuntimeError("Use separate production administrator credentials")
        if db.scalar(select(User.id).where(User.email.in_(demo_addresses))):
            raise RuntimeError("Demo accounts detected. Use a separate production database.")
        admin_email = settings.admin_email.strip().lower()
        existing = db.scalar(select(User).where(User.email == admin_email))
        if existing is None:
            db.add(
                User(
                    email=admin_email,
                    role="admin",
                    student_id=None,
                    password_hash=password_hash.hash(settings.admin_password),
                )
            )
            print("production mode: created initial admin account")
        elif existing.role != "admin":
            raise RuntimeError("ADMIN_EMAIL belongs to a student")
        else:
            print("production mode: admin account already exists")
        return

    existing_users = set(db.scalars(select(User.email)).all())
    id_by_email = {s.email: s.id for s in db.scalars(select(Student)).all()}
    added_users = 0
    for email, role, _student_index, password in USERS:
        normalized = email.strip().lower()
        if normalized in existing_users:
            continue
        linked_student_id = (
            id_by_email.get(normalized) if role == "student" else None
        )
        db.add(
            User(
                email=normalized,
                role=role,
                student_id=linked_student_id,
                password_hash=password_hash.hash(password),
            )
        )
        added_users += 1

    if added_users:
        print(f"seeded users: +{added_users}")
    else:
        print("users seed skipped (data already exists)")


def seed_if_empty() -> None:
    with SessionLocal() as db:
        # All initial records are committed together. Replaying the seed would
        # restore cancelled enrollments and lessons the student unmarked.
        if settings.is_production:
            initialize = (
                not db.scalar(select(Course.id).limit(1))
                and not db.scalar(select(User.id).limit(1))
            )
        else:
            demo_admin = next(email for email, role, *_ in USERS if role == "admin")
            initialize = db.scalar(select(User.id).where(User.email == demo_admin)) is None
        if initialize:
            _seed_catalog(db)
            _seed_lessons_and_progress(db)
        if initialize or settings.is_production:
            _seed_users(db)
        db.commit()


if __name__ == "__main__":
    seed_if_empty()
