"""Services layer: application rules without HTTP and without GraphQL."""

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import Course, Enrollment, Student, User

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


class ServiceError(Exception):
    """Expected error: carries a code that REST and GraphQL translate differently."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        constraint_name = getattr(exc.orig.diag, "constraint_name", None)
        known = CONSTRAINT_ERRORS.get(constraint_name)
        if known is None:
            raise  # a bug in the code, let it be a 500
        raise ServiceError(*known) from exc


def create_student(db: Session, name: str, email: str) -> Student:
    cleaned_name = name.strip()
    if len(cleaned_name) < 2:
        raise ServiceError("INVALID_NAME", "Name must have at least 2 characters")
    student = Student(name=cleaned_name, email=email.strip().lower())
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