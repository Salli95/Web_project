"""Catalog recommendations, retrieval and grounded answers (AI-01–07)."""

import hashlib
import json
import math
import re
from functools import lru_cache
from pathlib import Path
from time import monotonic

from openai import OpenAI, OpenAIError
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from config import settings
from models import Course, CourseEmbedding, Enrollment, User
from service_error import ServiceError

PROMPTS = Path(__file__).with_name("prompts")
EMPTY = "В каталоге нет подходящих курсов"
GEMINI_OPENAI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
GENERATION_TIMEOUT = 45.0


class Item(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    courseId: str
    reason: str = Field(min_length=1, max_length=300)


class Recommendations(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recommendations: list[Item] = Field(min_length=1, max_length=5)


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    answer: str = Field(min_length=1, max_length=3000)
    courseIds: list[str]


def unavailable() -> ServiceError:
    return ServiceError(
        "AI_UNAVAILABLE", "Сервис временно недоступен. Повторите позже."
    )


@lru_cache(maxsize=1)
def client() -> OpenAI:
    if not settings.openai_api_key.strip():
        raise unavailable()
    base_url = settings.openai_base_url.strip() or None
    return OpenAI(
        api_key=settings.openai_api_key.strip(),
        base_url=base_url,
        timeout=18,
        max_retries=0,
    )


@lru_cache(maxsize=1)
def embedding_client() -> OpenAI:
    gemini_key = settings.gemini_api_key.strip()
    if gemini_key:
        return OpenAI(
            api_key=gemini_key,
            base_url=GEMINI_OPENAI_BASE_URL,
            timeout=18,
            max_retries=0,
        )
    return client()


def metadata() -> dict:
    return {
        "mode": settings.ai_mode,
        "model": settings.openai_model if settings.ai_mode == "live" else "mock",
    }


def embedding_model() -> str:
    if settings.ai_mode != "live":
        return "mock-bow-v1"
    if settings.gemini_api_key.strip():
        return settings.gemini_embedding_model.strip() or "gemini-embedding-2"
    return settings.openai_embedding_model


def report(model: str, start: float, tokens: int) -> None:
    print(
        json.dumps(
            {
                "model": model,
                "ms": round((monotonic() - start) * 1000),
                "tokens": tokens,
            }
        )
    )


def report_provider_error(operation: str, error: OpenAIError) -> None:
    # Provider messages can contain request data or credentials.
    print(json.dumps({
        "event": "ai_provider_error",
        "operation": operation,
        "error": type(error).__name__,
        "status": getattr(error, "status_code", None),
    }))


def bag(text: str) -> list[float]:
    vector = [0.0] * settings.embedding_dimensions
    for word in re.findall(r"\w+", text.casefold()):
        bucket = int.from_bytes(
            hashlib.blake2s(word.encode(), digest_size=4).digest(), "big"
        )
        vector[bucket % len(vector)] += 1
    return vector


def embed(text: str) -> list[float]:
    start, tokens = monotonic(), 0
    try:
        if settings.ai_mode == "mock":
            return bag(text)
        result = embedding_client().embeddings.create(
            input=text,
            model=embedding_model(),
            dimensions=settings.embedding_dimensions,
        )
        tokens = result.usage.total_tokens if result.usage else 0
        vector = result.data[0].embedding
        if len(vector) != settings.embedding_dimensions or not all(
            map(math.isfinite, vector)
        ):
            raise unavailable()
        return vector
    except OpenAIError as error:
        report_provider_error("embedding", error)
        raise unavailable() from None
    except (IndexError, AttributeError, ValueError, TypeError):
        raise unavailable() from None
    finally:
        report(embedding_model(), start, tokens)


def cosine(a: list[float], b: list[float]) -> float:
    norm = math.hypot(*a) * math.hypot(*b)
    if not norm or len(a) != len(b):
        return 0.0
    return min(1.0, sum(x * y for x, y in zip(a, b)) / norm)


def document(course: Course) -> str:
    return "\n".join((course.title, course.description, course.level))


def digest(course: Course) -> str:
    return hashlib.sha256(document(course).encode()).hexdigest()


def current(course: Course, row: CourseEmbedding | None) -> bool:
    return (
        row is not None
        and row.model == embedding_model()
        and len(row.embedding) == settings.embedding_dimensions
        and row.content_hash == digest(course)
    )


def update_course_embedding(db: Session, course: Course) -> bool:
    if current(course, db.get(CourseEmbedding, course.id)):
        return False
    data = dict(
        model=embedding_model(),
        content_hash=digest(course),
        embedding=embed(document(course)),
        updated_at=func.now(),
    )
    # A slow provider response must not replace a newer revision.
    db.refresh(course, with_for_update=True)
    if data["content_hash"] != digest(course):
        db.rollback()
        return False
    stmt = insert(CourseEmbedding).values(course_id=course.id, **data)
    db.execute(stmt.on_conflict_do_update(index_elements=["course_id"], set_=data))
    db.commit()
    return True


def search_courses(db: Session, query: str, limit: int) -> list[dict]:
    vector = embed(query)
    rows = db.execute(
        select(Course, CourseEmbedding)
        .join(CourseEmbedding)
        .where(CourseEmbedding.model == embedding_model())
    )
    hits = []
    for course, row in rows:
        if current(course, row):
            score = cosine(vector, row.embedding)
            if score >= settings.search_min_score:
                hits.append(
                    dict(courseId=course.id, title=course.title, score=round(score, 6))
                )
    return sorted(hits, key=lambda hit: (-hit["score"], hit["courseId"]))[:limit]


def public(course: Course) -> dict:
    return {
        key: getattr(course, key)
        for key in ("id", "title", "description", "credits", "level")
    }


def generate(prompt: str, data: dict, validate):
    instructions = (PROMPTS / prompt).read_text(encoding="utf8")
    messages = [{"role": "user", "content": json.dumps(data, ensure_ascii=False)}]
    if settings.openai_base_url.strip():
        # OpenAI-compatible gateways often require the word "json" inside input messages.
        messages.append(
            {"role": "developer", "content": "Respond with valid JSON only."}
        )
    for _ in range(2):
        start, tokens = monotonic(), 0
        try:
            response = client().responses.create(
                model=settings.openai_model,
                instructions=instructions,
                input=messages,
                text={"format": {"type": "json_object"}},
                max_output_tokens=900,
                store=False,
                timeout=GENERATION_TIMEOUT,
            )
            tokens = response.usage.total_tokens if response.usage else 0
            raw = response.output_text
            if not isinstance(raw, str):
                raise ValueError("Missing output")
            return validate(raw)
        except OpenAIError as error:
            report_provider_error("generation", error)
            raise unavailable() from None
        except (ValidationError, ValueError):
            continue
        finally:
            report(settings.openai_model, start, tokens)
    raise ServiceError("AI_BAD_RESPONSE", "Не удалось получить корректный ответ.")


def recommend_courses(db: Session, user: User, interests: str) -> dict:
    enrolled = select(Enrollment.course_id).where(
        Enrollment.student_id == user.student_id
    )
    courses = list(
        db.scalars(select(Course).where(Course.id.not_in(enrolled)).order_by(Course.id))
    )
    if not courses:
        raise ServiceError("AI_UNAVAILABLE", "Нет доступных курсов для рекомендации.")
    allowed = {c.id for c in courses}

    def validate(raw: str) -> Recommendations:
        result = Recommendations.model_validate_json(raw)
        ids = {r.courseId for r in result.recommendations}
        if len(ids) != len(result.recommendations) or not ids <= allowed:
            raise ValueError("Unexpected course IDs")
        return result

    if settings.ai_mode == "mock":
        start = monotonic()
        vector = bag(interests)
        courses.sort(key=lambda c: -cosine(vector, bag(document(c))))
        result = validate(
            json.dumps(
                {
                    "recommendations": [
                        {
                            "courseId": c.id,
                            "reason": f"{c.title} · {c.level}. {c.description}"[:300],
                        }
                        for c in courses[:3]
                    ]
                }
            )
        )
        report("mock", start, 0)
    else:
        result = generate(
            "advisor.md",
            {"interests": interests, "courses": list(map(public, courses))},
            validate,
        )
    return {**metadata(), **result.model_dump()}


def ask_catalog(db: Session, question: str) -> dict:
    hits = search_courses(db, question, 4)
    empty = {**metadata(), "answer": EMPTY, "sources": []}
    if not hits:
        return empty
    ids = [hit["courseId"] for hit in hits]
    courses = {
        c.id: public(c) for c in db.scalars(select(Course).where(Course.id.in_(ids)))
    }
    if settings.ai_mode == "mock":
        best = courses[ids[0]]
        answer = f"{best['title']} — {best['description']}"
    else:
        result = generate(
            "answer.md",
            {"question": question, "courses": list(courses.values())},
            Answer.model_validate_json,
        )
        hits = [hit for hit in hits if hit["courseId"] in result.courseIds]
        if not hits or result.answer == EMPTY:
            return empty
        answer = re.sub(r"(?:https?://|/courses/)\S+", "", result.answer).strip()
        if not answer:
            return empty
    return {**metadata(), "answer": answer, "sources": hits}
