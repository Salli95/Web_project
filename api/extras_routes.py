"""REST routes for extra features: favorites, similar courses, lesson comments (FX-01, FX-02)."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import Field, field_validator
from sqlalchemy.orm import Session

import extras_service
import problem
from auth import CurrentUser
from db import get_db
from pagination import Page
from rate_limit import comment_limiter
from schemas import CamelModel, CourseOut, StrictCamelModel

SessionDep = Annotated[Session, Depends(get_db)]
router = APIRouter(tags=["extras"])


class SimilarCourseOut(CamelModel):
    course_id: str
    id: str
    title: str
    score: float


class CommentIn(StrictCamelModel):
    text: str = Field(min_length=1, max_length=1000)

    @field_validator("text")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not 1 <= len(cleaned) <= 1000:
            raise ValueError("Comment must be between 1 and 1000 characters")
        return cleaned


class CommentOut(CamelModel):
    id: int
    student_id: int
    student_name: str
    text: str
    created_at: datetime


def _require_student_id(user: CurrentUser) -> int:
    if user.role != "student" or user.student_id is None:
        raise HTTPException(403, "Student account required")
    return user.student_id


@router.get(
    "/favorites",
    response_model=list[CourseOut],
    summary="List the signed-in student's favorite courses",
    responses=problem.errors(401, 403, 422),
)
def list_favorites(db: SessionDep, user: CurrentUser, p: Page):
    student_id = _require_student_id(user)
    return extras_service.list_favorites(db, student_id, **p)


@router.put(
    "/favorites/{course_id}",
    status_code=204,
    summary="Add a course to the signed-in student's favorites",
    responses=problem.errors(401, 403, 404),
)
def add_favorite(course_id: str, db: SessionDep, user: CurrentUser):
    student_id = _require_student_id(user)
    extras_service.add_favorite(db, student_id, course_id)
    return Response(status_code=204)


@router.delete(
    "/favorites/{course_id}",
    status_code=204,
    summary="Remove a course from the signed-in student's favorites",
    responses=problem.errors(401, 403),
)
def remove_favorite(course_id: str, db: SessionDep, user: CurrentUser):
    student_id = _require_student_id(user)
    extras_service.remove_favorite(db, student_id, course_id)
    return Response(status_code=204)


@router.get(
    "/courses/{course_id}/similar",
    response_model=list[SimilarCourseOut],
    summary="Find similar courses using stored embeddings (no LLM call)",
    responses=problem.errors(404, 422),
)
def similar_courses(
    course_id: str,
    db: SessionDep,
    limit: Annotated[int, Query(ge=1, le=10)] = 4,
):
    return extras_service.find_similar_courses(db, course_id, limit=limit)


@router.get(
    "/lessons/{lesson_id}/comments",
    response_model=list[CommentOut],
    summary="List comments for a lesson (same access rules as viewing the lesson)",
    responses=problem.errors(401, 403, 404, 422),
)
def list_lesson_comments(lesson_id: int, db: SessionDep, user: CurrentUser, p: Page):
    try:
        return extras_service.list_lesson_comments(
            db, lesson_id, role=user.role, student_id=user.student_id, **p
        )
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from None


@router.post(
    "/lessons/{lesson_id}/comments",
    response_model=CommentOut,
    status_code=201,
    summary="Post a comment on a lesson (rate-limited to 5 per minute)",
    responses=problem.errors(401, 403, 404, 422, 429),
)
def create_lesson_comment(
    lesson_id: int,
    data: CommentIn,
    db: SessionDep,
    user: CurrentUser,
):
    comment_limiter.enforce(
        f"comment:{user.id}",
        "Comment rate limit exceeded (5 comments per minute)",
    )
    try:
        return extras_service.create_lesson_comment(
            db,
            lesson_id,
            role=user.role,
            student_id=user.student_id,
            text=data.text,
        )
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from None


@router.delete(
    "/comments/{comment_id}",
    status_code=204,
    summary="Delete a lesson comment (owner or admin)",
    responses=problem.errors(401, 403, 404),
)
def delete_comment(comment_id: int, db: SessionDep, user: CurrentUser):
    try:
        extras_service.delete_comment(
            db, comment_id, role=user.role, student_id=user.student_id
        )
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from None
    return Response(status_code=204)
