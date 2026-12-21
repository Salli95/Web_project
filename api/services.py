"""Services layer: application rules without HTTP and without GraphQL."""

import logging

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import Course, Enrollment, Lesson, Student
from video_storage import delete_video_file

logger = logging.getLogger("course_catalog.services")

# Constraint name -> (code, message). Names come from naming_convention in db.py.
CONSTRAINT_ERRORS = {
    "students_email_key": ("EMAIL_TAKEN", "Student with this email already exists"),
    "courses_pkey": ("COURSE_ID_TAKEN", "Course with this ID already exists"),
    "enrollments_course_id_student_id_key": (
        "ALREADY_ENROLLED",
        "Student is already enrolled in this course",
    ),
    "enrollments_course_id_fkey": ("COURSE_NOT_FOUND", "Course not found"),
    "enrollments_student_id_fkey": ("STUDENT_NOT_FOUND", "Student not found"),
}


class ServiceError(Exception):
    """Expected error: carries a code that REST and GraphQL translate differently."""

    def __init__(
        self,
        code: str,
        message: str,
        headers: dict[str, str] | None = None,
    ):
        super().__init__(message)
        self.code = code
        self.message = message
        self.headers = headers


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
    """Invoke DevOps/AI embedding update when available without failing course saves."""
    try:
        import ai_service  # type: ignore[import-not-found]
    except ImportError:
        return
    updater = getattr(ai_service, "update_course_embedding", None)
    if not callable(updater):
        return
    try:
        updater(db, course)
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


def create_student(db: Session, name: str, email: str) -> Student:
    if len(name.strip()) < 2:
        raise ServiceError("INVALID_NAME", "Name must have at least 2 characters")
    student = Student(name=name, email=email)
    db.add(student)
    commit(db)
    db.refresh(student)
    return student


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