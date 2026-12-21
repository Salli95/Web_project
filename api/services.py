"""Services layer: application rules without HTTP and without GraphQL."""

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import Course, Enrollment, Student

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