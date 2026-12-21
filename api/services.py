"""Services layer: application rules without HTTP and without GraphQL."""

import logging

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ai_service import update_course_embedding
from config import settings
from models import Course, Enrollment, Lesson, LessonProgress, Student, User
from schemas import validate_student_email
from service_error import ServiceError
from video_storage import delete_video_file

logger = logging.getLogger("course_catalog.services")

# Constraint name -> (code, message). Names come from naming_convention in db.py.
CONSTRAINT_ERRORS = {
    "students_email_key": ("EMAIL_TAKEN", "Student with this email already exists"),
    "users_email_key": ("EMAIL_TAKEN", "Email is already in use"),
    "courses_pkey": ("COURSE_ID_TAKEN", "Course with this ID already exists"),
    "enrollments_course_id_student_id_key": (
        "ALREADY_ENROLLED",
        "Student is already enrolled in this course",
    ),
    "enrollments_course_id_fkey": ("COURSE_NOT_FOUND", "Course not found"),
    "enrollments_student_id_fkey": ("STUDENT_NOT_FOUND", "Student not found"),
}


def commit(
    db: Session,
    constraint_overrides: dict[str, tuple[str, str]] | None = None,
) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        constraint_name = getattr(exc.orig.diag, "constraint_name", None)
        known = None
        if constraint_overrides:
            known = constraint_overrides.get(constraint_name)
        if known is None:
            known = CONSTRAINT_ERRORS.get(constraint_name)
        if known is None:
            raise  # a bug in the code, let it be a 500
        raise ServiceError(*known) from exc


def course_with_aggregates_query():
    """Return a select statement computing lesson and enrollment counts without N+1."""
    lesson_stats = (
        select(
            Lesson.course_id.label("course_id"),
            func.count(Lesson.id).label("lessons_count"),
            func.coalesce(func.sum(Lesson.duration_seconds), 0).label(
                "duration_seconds"
            ),
        )
        .where(Lesson.video_key.is_not(None))
        .group_by(Lesson.course_id)
        .subquery()
    )
    enrollment_stats = (
        select(
            Enrollment.course_id.label("course_id"),
            func.count(Enrollment.id).label("enrolled_count"),
        )
        .group_by(Enrollment.course_id)
        .subquery()
    )
    return (
        select(
            Course.id,
            Course.title,
            Course.description,
            Course.credits,
            Course.is_elective,
            Course.likes,
            Course.level,
            func.coalesce(lesson_stats.c.lessons_count, 0).label(
                "lessons_count"
            ),
            func.coalesce(lesson_stats.c.duration_seconds, 0).label(
                "duration_seconds"
            ),
            func.coalesce(enrollment_stats.c.enrolled_count, 0).label(
                "enrolled_count"
            ),
        )
        .outerjoin(lesson_stats, lesson_stats.c.course_id == Course.id)
        .outerjoin(enrollment_stats, enrollment_stats.c.course_id == Course.id)
    )


def list_courses(
    db: Session,
    *,
    is_elective: bool | None = None,
    level: str | None = None,
    sort: str = "popular",
    q: str | None = None,
    offset: int = 0,
    limit: int = 20,
) -> tuple[list[dict], int]:
    """List courses with aggregates and total matching count in 2 SQL queries."""
    filters = []
    if q is not None:
        filters.append(Course.title.ilike(f"%{q}%"))
    if is_elective is not None:
        filters.append(Course.is_elective == is_elective)
    if level is not None:
        filters.append(Course.level == level)

    count_stmt = select(func.count(Course.id))
    data_stmt = course_with_aggregates_query()
    for condition in filters:
        count_stmt = count_stmt.where(condition)
        data_stmt = data_stmt.where(condition)

    if sort == "title":
        data_stmt = data_stmt.order_by(Course.title, Course.id)
    else:
        data_stmt = data_stmt.order_by(Course.likes.desc(), Course.id)

    data_stmt = data_stmt.limit(limit).offset(offset)
    total = int(db.scalar(count_stmt) or 0)
    rows = [dict(row) for row in db.execute(data_stmt).mappings().all()]
    return rows, total


def get_course_detail(db: Session, course_id: str) -> dict:
    row = (
        db.execute(
            course_with_aggregates_query().where(Course.id == course_id)
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    return dict(row)


def _try_refresh_embedding(db: Session, course: Course) -> None:
    # The course transaction is already committed. Reindex can recover later.
    try:
        update_course_embedding(db, course)
    except Exception as exc:
        db.rollback()
        logger.warning(
            "Embedding update skipped for course %s: %s",
            course.id,
            type(exc).__name__,
        )


def create_course(
    db: Session,
    *,
    course_id: str,
    title: str,
    description: str,
    credits: int,
    level: str,
    is_elective: bool,
) -> dict:
    course = Course(
        id=course_id,
        title=title,
        description=description,
        credits=credits,
        level=level,
        is_elective=is_elective,
        likes=0,
    )
    db.add(course)
    commit(db)
    db.refresh(course)
    _try_refresh_embedding(db, course)
    return get_course_detail(db, course.id)


def update_course(
    db: Session,
    course_id: str,
    *,
    title: str,
    description: str,
    credits: int,
    level: str,
    is_elective: bool,
) -> dict:
    course = db.get(Course, course_id)
    if course is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    course.title = title
    course.description = description
    course.credits = credits
    course.level = level
    course.is_elective = is_elective
    commit(db)
    db.refresh(course)
    _try_refresh_embedding(db, course)
    return get_course_detail(db, course.id)


def delete_course(db: Session, course_id: str) -> None:
    course = db.get(Course, course_id)
    if course is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    video_keys = list(
        db.scalars(
            select(Lesson.video_key).where(
                Lesson.course_id == course_id,
                Lesson.video_key.is_not(None),
            )
        ).all()
    )
    db.delete(course)
    commit(
        db,
        constraint_overrides={
            "enrollments_course_id_fkey": (
                "COURSE_HAS_ENROLLMENTS",
                "Cannot delete a course that has active enrollments",
            )
        },
    )
    for key in video_keys:
        delete_video_file(key)


def delete_enrollment(
    db: Session, enrollment_id: int, actor_role: str, actor_student_id: int | None
) -> str:
    """Cancel an enrollment (keeping lesson_progress) and return its course_id."""
    enrollment = db.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise ServiceError("ENROLLMENT_NOT_FOUND", "Enrollment not found")
    if actor_role != "admin" and actor_student_id != enrollment.student_id:
        raise PermissionError("You can cancel only your own enrollment")
    course_id = enrollment.course_id
    db.delete(enrollment)
    commit(db)
    return course_id


def count_course_enrollments(db: Session, course_id: str) -> int:
    return int(
        db.scalar(
            select(func.count(Enrollment.id)).where(
                Enrollment.course_id == course_id
            )
        )
        or 0
    )


def serialize_lesson_admin(lesson: Lesson) -> dict:
    """Serialize a lesson for admin/detail responses without exposing video_key."""
    return {
        "id": lesson.id,
        "course_id": lesson.course_id,
        "position": lesson.position,
        "title": lesson.title,
        "description": lesson.description,
        "duration_seconds": lesson.duration_seconds,
        "is_preview": lesson.is_preview,
        "has_video": lesson.video_key is not None,
        "video_type": lesson.video_type,
        "video_size": lesson.video_size,
    }


def serialize_lesson_public(lesson: Lesson) -> dict:
    return {
        "id": lesson.id,
        "position": lesson.position,
        "title": lesson.title,
        "duration_seconds": lesson.duration_seconds,
        "is_preview": lesson.is_preview,
    }


def is_enrolled(db: Session, course_id: str, student_id: int | None) -> bool:
    if student_id is None:
        return False
    exists = db.scalar(
        select(Enrollment.id).where(
            Enrollment.course_id == course_id,
            Enrollment.student_id == student_id,
        )
    )
    return exists is not None


def list_course_lessons(
    db: Session, course_id: str, *, is_admin: bool, offset: int, limit: int
) -> list[dict]:
    if db.get(Course, course_id) is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    stmt = (
        select(Lesson)
        .where(Lesson.course_id == course_id)
        .order_by(Lesson.position, Lesson.id)
    )
    if not is_admin:
        stmt = stmt.where(Lesson.video_key.is_not(None))
    lessons = db.scalars(stmt.offset(offset).limit(limit)).all()
    if is_admin:
        return [serialize_lesson_admin(lesson) for lesson in lessons]
    return [serialize_lesson_public(lesson) for lesson in lessons]


def create_lesson(
    db: Session,
    course_id: str,
    *,
    title: str,
    description: str,
    duration_seconds: int,
    position: int | None,
    is_preview: bool,
) -> dict:
    if db.get(Course, course_id) is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    if position is None:
        max_pos = db.scalar(
            select(func.coalesce(func.max(Lesson.position), 0)).where(
                Lesson.course_id == course_id
            )
        )
        position = int(max_pos or 0) + 1
    lesson = Lesson(
        course_id=course_id,
        position=position,
        title=title,
        description=description,
        duration_seconds=duration_seconds,
        is_preview=is_preview,
    )
    db.add(lesson)
    commit(db)
    db.refresh(lesson)
    return serialize_lesson_admin(lesson)


def get_lesson_for_actor(
    db: Session,
    lesson_id: int,
    *,
    role: str,
    student_id: int | None,
) -> Lesson:
    """Enforce draft hiding (404) and lesson access rules (403) from Table 5.1."""
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    if role == "admin":
        return lesson
    if lesson.video_key is None:
        raise ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    if lesson.is_preview or is_enrolled(db, lesson.course_id, student_id):
        return lesson
    raise PermissionError("Enroll in this course to access this lesson")


def update_lesson(
    db: Session,
    lesson_id: int,
    *,
    title: str,
    description: str,
    duration_seconds: int,
    position: int,
    is_preview: bool,
) -> dict:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    lesson.title = title
    lesson.description = description
    lesson.duration_seconds = duration_seconds
    lesson.position = position
    lesson.is_preview = is_preview
    commit(db)
    db.refresh(lesson)
    return serialize_lesson_admin(lesson)


def delete_lesson(db: Session, lesson_id: int) -> None:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    video_key = lesson.video_key
    db.delete(lesson)
    commit(db)
    delete_video_file(video_key)


def compute_progress(
    published_lesson_ids: list[int], completed_set: set[int]
) -> dict:
    completed_ids = [lid for lid in published_lesson_ids if lid in completed_set]
    total = len(published_lesson_ids)
    completed = len(completed_ids)
    percent = (completed * 100) // total if total > 0 else 0
    next_lesson_id = next(
        (lid for lid in published_lesson_ids if lid not in completed_set), None
    )
    return {
        "completed_lesson_ids": completed_ids,
        "completed_lessons": completed,
        "total_lessons": total,
        "percent": percent,
        "next_lesson_id": next_lesson_id,
    }


def get_course_progress(
    db: Session, course_id: str, student_id: int | None
) -> dict:
    if db.get(Course, course_id) is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    if not is_enrolled(db, course_id, student_id):
        return {
            "completed_lesson_ids": [],
            "completed_lessons": 0,
            "total_lessons": 0,
            "percent": 0,
            "next_lesson_id": None,
        }
    published_ids = list(
        db.scalars(
            select(Lesson.id)
            .where(Lesson.course_id == course_id, Lesson.video_key.is_not(None))
            .order_by(Lesson.position, Lesson.id)
        ).all()
    )
    if not published_ids:
        return compute_progress([], set())
    completed_ids = set(
        db.scalars(
            select(LessonProgress.lesson_id).where(
                LessonProgress.student_id == student_id,
                LessonProgress.lesson_id.in_(published_ids),
            )
        ).all()
    )
    return compute_progress(published_ids, completed_ids)


def set_lesson_progress(
    db: Session,
    lesson_id: int,
    *,
    role: str,
    student_id: int | None,
    completed: bool,
) -> dict:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or lesson.video_key is None:
        raise ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    if role == "admin" or student_id is None:
        raise PermissionError("Only enrolled students can mark lessons completed")
    if not is_enrolled(db, lesson.course_id, student_id):
        raise PermissionError("Only enrolled students can mark lessons completed")

    if completed:
        stmt = (
            pg_insert(LessonProgress)
            .values(student_id=student_id, lesson_id=lesson_id)
            .on_conflict_do_nothing(
                index_elements=["student_id", "lesson_id"]
            )
        )
        db.execute(stmt)
    else:
        row = db.get(LessonProgress, (student_id, lesson_id))
        if row is not None:
            db.delete(row)
    commit(db)
    return get_course_progress(db, lesson.course_id, student_id)


def create_student(db: Session, name: str, email: str) -> Student:
    cleaned_name = name.strip()
    if len(cleaned_name) < 2:
        raise ServiceError("INVALID_NAME", "Name must have at least 2 characters")
    # GraphQL's String input must satisfy the same contract as REST StudentOut.
    try:
        normalized = validate_student_email(email).lower()
    except ValueError as exc:
        raise ServiceError("INVALID_EMAIL", "Invalid email address") from exc
    student = Student(name=cleaned_name, email=normalized)
    db.add(student)
    commit(db)
    db.refresh(student)
    return student


def register_student(
    db: Session, email: str, name: str, password_hash: str
) -> User:
    """Create a student profile and user account in one transaction (FR-03)."""
    cleaned_name = name.strip()
    if len(cleaned_name) < 2:
        raise ServiceError("INVALID_NAME", "Name must have at least 2 characters")
    normalized_email = email.strip().lower()
    if settings.is_production:
        from seed_users import USERS

        if normalized_email in {row[0] for row in USERS}:
            raise ServiceError("EMAIL_TAKEN", "Reserved demo address")
    student = Student(name=cleaned_name, email=normalized_email)
    db.add(student)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        constraint_name = getattr(exc.orig.diag, "constraint_name", None)
        known = CONSTRAINT_ERRORS.get(constraint_name)
        if known is None:
            raise
        raise ServiceError(*known) from exc

    user = User(
        email=normalized_email,
        password_hash=password_hash,
        role="student",
        student_id=student.id,
    )
    db.add(user)
    commit(db)
    db.refresh(user)
    return user


def enroll(db: Session, course_id: str, student_id: int) -> Enrollment:
    enrollment = Enrollment(course_id=course_id, student_id=student_id)
    db.add(enrollment)
    commit(db)
    db.refresh(enrollment)
    return enrollment


def like_course(db: Session, course_id: str) -> Course:
    stmt = (
        update(Course)
        .where(Course.id == course_id)
        .values(likes=Course.likes + 1)
        .returning(Course)
    )
    course = db.scalars(stmt).one_or_none()
    if course is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    commit(db)
    return course
