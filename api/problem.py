"""REST: translating errors into the Problem Details format (RFC 9457)."""

from http import HTTPStatus

from fastapi import FastAPI, Request
from sqlalchemy.exc import OperationalError, InterfaceError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError

from security import log_security_event
from services import ServiceError

BASE = "https://example.com/problems/"

# service error code -> (HTTP status, end of the type address, title)
PROBLEMS = {
    "EMAIL_TAKEN": (409, "email-taken", "Email already in use"),
    "ALREADY_ENROLLED": (409, "already-enrolled", "Already enrolled"),
    "COURSE_ID_TAKEN": (409, "course-id-taken", "Course ID already in use"),
    "COURSE_HAS_ENROLLMENTS": (
        409,
        "course-has-enrollments",
        "Course has active enrollments",
    ),
    "COURSE_NOT_FOUND": (404, "course-not-found", "Course not found"),
    "STUDENT_NOT_FOUND": (404, "student-not-found", "Student not found"),
    "ENROLLMENT_NOT_FOUND": (404, "enrollment-not-found", "Enrollment not found"),
    "LESSON_NOT_FOUND": (404, "lesson-not-found", "Lesson not found"),
    "VIDEO_NOT_FOUND": (404, "video-not-found", "Video not found"),
    "COMMENT_NOT_FOUND": (404, "comment-not-found", "Comment not found"),
    "VIDEO_TOO_LARGE": (413, "video-too-large", "Video file too large"),
    "UNSUPPORTED_VIDEO_TYPE": (
        415,
        "unsupported-video-type",
        "Unsupported video format",
    ),
    "INVALID_NAME": (422, "invalid-name", "Invalid name"),
    "INVALID_EMAIL": (422, "invalid-email", "Invalid email"),
    "RATE_LIMITED": (429, "rate-limited", "Too many requests"),
    "AI_BAD_RESPONSE": (502, "ai-bad-response", "Invalid AI response"),
    "AI_UNAVAILABLE": (503, "ai-unavailable", "AI service unavailable"),
    "DB_UNAVAILABLE": (503, "db-unavailable", "Database unavailable"),
}


class Problem(BaseModel):
    """Problem Details (RFC 9457)."""
    type: str
    title: str
    status: int
    detail: str | None = None
    instance: str | None = None
    errors: list[dict[str, str]] | None = None


def errors(*codes: int) -> dict:
    """For the responses= parameter: declares that the route may return these codes in the Problem Details format."""
    schema = Problem.model_json_schema()
    return {
        code: {
            "description": HTTPStatus(code).phrase,
            "content": {"application/problem+json": {"schema": schema}},
        }
        for code in codes
    }


def problem(
    request: Request,
    status: int,
    title: str,
    detail: str | None = None,
    type: str = "about:blank",
    headers: dict | None = None,
    **extra,
) -> JSONResponse:
    body = {"type": type, "title": title, "status": status}
    if detail:
        body["detail"] = detail
    body["instance"] = request.url.path
    body.update(extra)
    return JSONResponse(
        body,
        status_code=status,
        headers=headers,
        media_type="application/problem+json",
    )


def install(app: FastAPI) -> None:
    @app.exception_handler(OperationalError)
    @app.exception_handler(InterfaceError)
    async def on_database_failure(request: Request, exc: Exception):
        return problem(request, 503, "Database unavailable", type=BASE + "db-unavailable")

    @app.exception_handler(ServiceError)
    async def on_service_error(request: Request, exc: ServiceError):
        status, slug, title = PROBLEMS[exc.code]
        if status == 429:
            log_security_event(status, "rate_limited", user_id=getattr(request.state, "user_id", None), path=request.url.path)
        extra = {}
        if status == 422:
            field = "email" if exc.code == "INVALID_EMAIL" else "name"
            extra["errors"] = [{"field": field, "message": exc.message}]
        return problem(
            request,
            status,
            title,
            detail=exc.message,
            type=BASE + slug,
            headers=exc.headers,
            **extra,
        )

    @app.exception_handler(StarletteHTTPException)
    async def on_http_error(request: Request, exc: StarletteHTTPException):
        title = HTTPStatus(exc.status_code).phrase
        detail = exc.detail if exc.detail != title else None
        if exc.status_code in (401, 403, 429) and not getattr(
            request.state, "security_logged", False
        ):
            log_security_event(
                exc.status_code,
                "access_denied",
                email=getattr(request.state, "auth_email", None),
                user_id=getattr(request.state, "user_id", None),
                path=request.url.path,
            )
        err_type = (
            BASE + "rate-limited" if exc.status_code == 429 else "about:blank"
        )
        return problem(
            request,
            exc.status_code,
            title,
            detail=detail,
            type=err_type,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(request: Request, exc: RequestValidationError):
        errors = [
            {
                "field": ".".join(str(part) for part in err["loc"][1:])
                or str(err["loc"][0]),
                "message": err["msg"],
            }
            for err in exc.errors()
        ]
        text = f"{len(errors)} invalid value(s) in the request"
        return problem(
            request,
            422,
            "Validation failed",
            text,
            type=BASE + "validation-error",
            errors=errors,
        )

    @app.exception_handler(Exception)
    async def on_unexpected_error(request: Request, exc: Exception):
        # Never leak tracebacks, SQL text, or connection details (SEC-12).
        import logging

        logging.getLogger("course_catalog").error(
            "Unhandled error on %s %s: %s",
            request.method,
            request.url.path,
            type(exc).__name__,
        )
        return problem(
            request,
            500,
            "Internal Server Error",
            detail="An unexpected error occurred",
            type=BASE + "internal-error",
        )
