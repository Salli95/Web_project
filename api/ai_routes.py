"""REST adapter routes for AI search, recommendations, and RAG (AI-02..AI-07).

Delegates model, prompt, and embedding logic to DevOps/AI's `ai_service` module.
Expected `ai_service` interface:
  - Exceptions: `AiUnavailableError`, `AiBadResponseError`
  - `search_courses(db: Session, query: str, limit: int) -> list[dict]`
  - `recommend_courses(db: Session, user: User, interests: str) -> dict`
  - `ask_catalog(db: Session, question: str) -> dict`
  - `update_course_embedding(db: Session, course: Course) -> None` (called from services.py)
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import Field, field_validator
from sqlalchemy.orm import Session

import problem
from auth import CurrentUser
from db import get_db
from rate_limit import ai_limiter
from schemas import CamelModel, StrictCamelModel
from services import ServiceError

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


def _load_ai_service() -> Any:
    try:
        import ai_service  # type: ignore[import-not-found]
    except ImportError:
        raise ServiceError(
            "AI_UNAVAILABLE", "AI service is currently unavailable"
        ) from None
    return ai_service


def _call_ai(ai_module: Any, func_name: str, *args: Any, **kwargs: Any) -> Any:
    func = getattr(ai_module, func_name, None)
    if not callable(func):
        raise ServiceError(
            "AI_UNAVAILABLE", "AI service is currently unavailable"
        )
    unavailable_exc = getattr(ai_module, "AiUnavailableError", ())
    bad_response_exc = getattr(ai_module, "AiBadResponseError", ())
    try:
        return func(*args, **kwargs)
    except ServiceError:
        raise
    except Exception as exc:
        if bad_response_exc and isinstance(exc, bad_response_exc):
            raise ServiceError(
                "AI_BAD_RESPONSE", "AI returned an invalid response"
            ) from exc
        if unavailable_exc and isinstance(exc, unavailable_exc):
            raise ServiceError(
                "AI_UNAVAILABLE", "AI service is currently unavailable"
            ) from exc
        raise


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
    module = _load_ai_service()
    return _call_ai(module, "search_courses", db, cleaned, limit)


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
    module = _load_ai_service()
    return _call_ai(module, "recommend_courses", db, user, data.interests)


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
    module = _load_ai_service()
    return _call_ai(module, "ask_catalog", db, data.question)
