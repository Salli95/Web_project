"""Service functions for extra features: favorites, similar courses, lesson comments (FX-01, FX-02)."""

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from ai_service import cosine, current, embedding_model
from models import Course, CourseEmbedding, Favorite, LessonComment, Student
import services
from services import ServiceError, commit


def list_favorites(db: Session, student_id: int, *, offset: int, limit: int) -> list[dict]:
    stmt = (
        services.course_with_aggregates_query()
        .join(Favorite, Favorite.course_id == Course.id)
        .where(Favorite.student_id == student_id)
        .order_by(Favorite.created_at.desc(), Course.id)
        .offset(offset)
        .limit(limit)
    )
    return [dict(row) for row in db.execute(stmt).mappings().all()]


def add_favorite(db: Session, student_id: int, course_id: str) -> None:
    if db.get(Course, course_id) is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    stmt = (
        pg_insert(Favorite)
        .values(student_id=student_id, course_id=course_id)
        .on_conflict_do_nothing(index_elements=["student_id", "course_id"])
    )
    db.execute(stmt)
    commit(db)


def remove_favorite(db: Session, student_id: int, course_id: str) -> None:
    row = db.get(Favorite, (student_id, course_id))
    if row is not None:
        db.delete(row)
        commit(db)


def find_similar_courses(db: Session, course_id: str, limit: int = 4) -> list[dict]:
    """Rank other courses by embedding cosine similarity without calling OpenAI."""
    course = db.get(Course, course_id)
    if course is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    target = db.get(CourseEmbedding, course_id)
    if not current(course, target):
        return []

    rows = db.execute(
        select(Course, CourseEmbedding)
        .join(Course, Course.id == CourseEmbedding.course_id)
        .where(
            CourseEmbedding.course_id != course_id,
            CourseEmbedding.model == embedding_model(),
        )
    ).all()

    scored = [
        {
            "course_id": candidate.id,
            "id": candidate.id,
            "title": candidate.title,
            "score": round(cosine(target.embedding, row.embedding), 4),
        }
        for candidate, row in rows
        if current(candidate, row)
    ]
    scored.sort(key=lambda item: (-item["score"], item["course_id"]))
    return scored[:limit]


def list_lesson_comments(
    db: Session,
    lesson_id: int,
    *,
    role: str,
    student_id: int | None,
    offset: int,
    limit: int,
) -> list[dict]:
    services.get_lesson_for_actor(db, lesson_id, role=role, student_id=student_id)
    rows = (
        db.execute(
            select(
                LessonComment.id,
                LessonComment.student_id,
                Student.name.label("student_name"),
                LessonComment.text,
                LessonComment.created_at,
            )
            .join(Student, Student.id == LessonComment.student_id)
            .where(LessonComment.lesson_id == lesson_id)
            .order_by(LessonComment.created_at, LessonComment.id)
            .offset(offset)
            .limit(limit)
        )
        .mappings()
        .all()
    )
    return [dict(row) for row in rows]


def create_lesson_comment(
    db: Session,
    lesson_id: int,
    *,
    role: str,
    student_id: int | None,
    text: str,
) -> dict:
    services.get_lesson_for_actor(db, lesson_id, role=role, student_id=student_id)
    if student_id is None:
        raise PermissionError("Only students with a profile can post comments")
    comment = LessonComment(
        lesson_id=lesson_id,
        student_id=student_id,
        text=text,
    )
    db.add(comment)
    commit(db)
    db.refresh(comment)
    student = db.get(Student, student_id)
    return {
        "id": comment.id,
        "student_id": comment.student_id,
        "student_name": student.name if student else "",
        "text": comment.text,
        "created_at": comment.created_at,
    }


def delete_comment(
    db: Session,
    comment_id: int,
    *,
    role: str,
    student_id: int | None,
) -> None:
    comment = db.get(LessonComment, comment_id)
    if comment is None:
        raise ServiceError("COMMENT_NOT_FOUND", "Comment not found")
    if role != "admin" and student_id != comment.student_id:
        raise PermissionError("You can delete only your own comment")
    db.delete(comment)
    commit(db)
