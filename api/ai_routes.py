"""Authenticated catalog assistant routes (AI-02–07)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from pydantic import Field, field_validator
from sqlalchemy.orm import Session

import ai_service
import problem
from auth import CurrentUser
from db import get_db
from rate_limit import ai_limiter
from schemas import CamelModel, StrictCamelModel

SessionDep = Annotated[Session, Depends(get_db)]
router = APIRouter(tags=["ai"])


class SearchResultOut(CamelModel):
    course_id: str
    title: str
    score: float


class RecommendIn(StrictCamelModel):
    interests: str = Field(min_length=3, max_length=500)

    @field_validator("interests")
    @classmethod
    def strip_interests(cls, value: str) -> str:
        cleaned = value.strip()
        if not 3 <= len(cleaned) <= 500:
            raise ValueError("Interests must be between 3 and 500 characters")
        return cleaned


class RecommendationItemOut(CamelModel):
    course_id: str
    reason: str = Field(max_length=300)


class RecommendOut(CamelModel):
    recommendations: list[RecommendationItemOut]
    mode: str
    model: str


class AskIn(StrictCamelModel):
    question: str = Field(min_length=3, max_length=500)

    @field_validator("question")
    @classmethod
    def strip_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not 3 <= len(cleaned) <= 500:
            raise ValueError("Question must be between 3 and 500 characters")
        return cleaned


class AskSourceOut(CamelModel):
    course_id: str
    title: str
    score: float


class AskOut(CamelModel):
    answer: str
    sources: list[AskSourceOut]
    mode: str
    model: str


@router.get(
    "/search",
    response_model=list[SearchResultOut],
    summary="Semantic course search by meaning",
    responses=problem.errors(401, 422, 429, 503),
)
def search_courses(
    request: Request,
    db: SessionDep,
    user: CurrentUser,
    q: Annotated[str, Query(min_length=2, max_length=200)],
    limit: Annotated[int, Query(ge=1, le=10)] = 5,
):
    cleaned = q.strip()
    if len(cleaned) < 2:
        return problem.problem(
            request,
            422,
            "Validation failed",
            detail="1 invalid value(s) in the request",
            type=problem.BASE + "validation-error",
            errors=[
                {
                    "field": "q",
                    "message": "Search query must be at least 2 characters",
                }
            ],
        )
    ai_limiter.enforce(
        f"ai:{user.id}", "AI rate limit exceeded (10 requests per minute)"
    )
    return ai_service.search_courses(db, cleaned, limit)


@router.post(
    "/ai/recommend",
    response_model=RecommendOut,
    summary="Get AI course recommendations excluding enrolled courses",
    responses=problem.errors(401, 422, 429, 502, 503),
)
def recommend_courses(
    data: RecommendIn,
    db: SessionDep,
    user: CurrentUser,
):
    ai_limiter.enforce(
        f"ai:{user.id}", "AI rate limit exceeded (10 requests per minute)"
    )
    return ai_service.recommend_courses(db, user, data.interests)


@router.post(
    "/ai/ask",
    response_model=AskOut,
    summary="Ask a question grounded in the course catalog (RAG)",
    responses=problem.errors(401, 422, 429, 502, 503),
)
def ask_catalog(
    data: AskIn,
    db: SessionDep,
    user: CurrentUser,
):
    ai_limiter.enforce(
        f"ai:{user.id}", "AI rate limit exceeded (10 requests per minute)"
    )
    return ai_service.ask_catalog(db, data.question)
