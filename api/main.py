import asyncio
from contextlib import asynccontextmanager
import logging
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.requests import ClientDisconnect

from graphql_api import graphql_app

import ai_routes
import auth
import counter
import extras_routes
import problem
import services
import video_storage
import ws
from auth import AdminUser, CurrentUser, OptionalUser, can_access_student
from config import settings
from db import get_db
from models import Course, Enrollment, Lesson, Student
from schemas import (
    CourseCreateIn,
    CourseLevel,
    CourseOut,
    CourseProgressOut,
    CourseStats,
    CourseUpdateIn,
    EnrollmentDetail,
    EnrollmentIn,
    EnrollmentOut,
    LessonAdminOut,
    LessonCreateIn,
    LessonDetailOut,
    LessonPublicOut,
    LessonUpdateIn,
    ProgressUpdateIn,
    StudentIn,
    StudentOut,
    UserOut,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    ws.hub.set_loop(asyncio.get_running_loop())
    try:
        yield
    finally:
        ws.hub.set_loop(None)


VIDEO_CONTENT = {
    mime: {"schema": {"type": "string", "format": "binary"}}
    for mime in ("video/mp4", "video/webm")
}

app = FastAPI(
    title="Course Catalog API",
    lifespan=lifespan,
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)
problem.install(app)
counter.install(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["Content-Type"],
    expose_headers=["X-Total-Count", "X-SQL-Queries", "Retry-After"],
)

SessionDep = Annotated[Session, Depends(get_db)]
app.include_router(auth.router)
app.include_router(ai_routes.router)
app.include_router(extras_routes.router)
app.include_router(ws.router)
app.include_router(graphql_app, prefix="/graphql")


def pagination(
    page: Annotated[int, Query(ge=1, description="Page number, starting from 1")] = 1,
    page_size: Annotated[
        int, Query(ge=1, le=100, description="Items per page (1-100)")
    ] = 20,
) -> dict[str, int]:
    return {"offset": (page - 1) * page_size, "limit": page_size}


def enrollment_details():
    return (
        select(
            Enrollment.id,
            Enrollment.course_id,
            Course.title.label("course_title"),
            Enrollment.student_id,
            Student.name.label("student_name"),
            Enrollment.enrolled_at,
        )
        .join(Enrollment.course)
        .join(Enrollment.student)
        .order_by(Enrollment.id)
    )


@app.get(
    "/health",
    response_model=dict[str, str],
    summary="Check API and database connectivity",
    responses=problem.errors(503),
)
def health_check(request: Request, db: SessionDep):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return problem.problem(
            request,
            503,
            "Service Unavailable",
            detail="Database is unavailable",
            type=problem.BASE + "db-unavailable",
        )
    return {"status": "ok"}


@app.get(
    "/me",
    response_model=UserOut,
    summary="Return the currently authenticated user profile",
    responses=problem.errors(401),
)
def read_me(user: CurrentUser):
    return user


@app.get(
    "/courses",
    response_model=list[CourseOut],
    summary="List courses with filters, sorting, pagination, and aggregates",
    responses=problem.errors(422),
)
def list_courses(
    response: Response,
    db: SessionDep,
    is_elective: bool | None = None,
    level: CourseLevel | None = None,
    sort: Literal["popular", "title"] = "popular",
    q: str | None = None,
    p: dict = Depends(pagination),
):
    rows, total = services.list_courses(
        db,
        is_elective=is_elective,
        level=level,
        sort=sort,
        q=q,
        offset=p["offset"],
        limit=p["limit"],
    )
    response.headers["X-Total-Count"] = str(total)
    return rows


@app.get(
    "/courses/{course_id}",
    response_model=CourseOut,
    summary="Get course details with lesson and enrollment aggregates",
    responses=problem.errors(404),
)
def get_course(course_id: str, db: SessionDep):
    return services.get_course_detail(db, course_id)


@app.post(
    "/courses",
    response_model=CourseOut,
    status_code=201,
    summary="Create a new course (admin only)",
    responses=problem.errors(401, 403, 409, 422),
)
def create_course(data: CourseCreateIn, db: SessionDep, _: AdminUser):
    return services.create_course(
        db,
        course_id=data.id,
        title=data.title,
        description=data.description,
        credits=data.credits,
        level=data.level,
        is_elective=data.is_elective,
    )


@app.put(
    "/courses/{course_id}",
    response_model=CourseOut,
    summary="Update course metadata (admin only)",
    responses=problem.errors(401, 403, 404, 422),
)
def update_course(
    course_id: str, data: CourseUpdateIn, db: SessionDep, _: AdminUser
):
    course = services.update_course(
        db,
        course_id,
        title=data.title,
        description=data.description,
        credits=data.credits,
        level=data.level,
        is_elective=data.is_elective,
    )
    ws.hub.broadcast_threadsafe({"type": "course.updated", "courseId": course_id})
    return course


@app.delete(
    "/courses/{course_id}",
    status_code=204,
    summary="Delete a course without enrollments and remove its lesson videos (admin only)",
    responses=problem.errors(401, 403, 404, 409),
)
def delete_course(course_id: str, db: SessionDep, _: AdminUser):
    services.delete_course(db, course_id)
    ws.hub.broadcast_threadsafe({"type": "course.deleted", "courseId": course_id})
    return Response(status_code=204)


@app.post(
    "/courses/{course_id}/like",
    response_model=CourseOut,
    summary="Increment a course like counter",
    responses=problem.errors(401, 404),
)
def like_course(course_id: str, db: SessionDep, _: CurrentUser):
    services.like_course(db, course_id)
    detail = services.get_course_detail(db, course_id)
    ws.hub.broadcast_threadsafe(
        {"type": "course.liked", "courseId": course_id, "likes": detail["likes"]}
    )
    return detail


@app.post(
    "/students",
    response_model=StudentOut,
    status_code=201,
    summary="Create a student record (admin only)",
    responses=problem.errors(401, 403, 409, 422),
)
def create_student(data: StudentIn, db: SessionDep, _: AdminUser):
    return services.create_student(db, data.name, data.email)


@app.post(
    "/enrollments",
    response_model=EnrollmentOut,
    status_code=201,
    summary="Enroll a student in a course (owner or admin)",
    responses=problem.errors(401, 403, 404, 409, 422),
)
def create_enrollment(data: EnrollmentIn, db: SessionDep, user: CurrentUser):
    if not can_access_student(user, data.student_id):
        raise HTTPException(403, "You can enroll only yourself")
    enrollment = services.enroll(db, data.course_id, data.student_id)
    enrolled = services.count_course_enrollments(db, data.course_id)
    ws.hub.broadcast_threadsafe(
        {
            "type": "enrollment.created",
            "courseId": data.course_id,
            "enrolled": enrolled,
        }
    )
    return enrollment


@app.delete(
    "/enrollments/{enrollment_id}",
    status_code=204,
    summary="Cancel an enrollment (owner or admin)",
    responses=problem.errors(401, 403, 404),
)
def delete_enrollment(
    enrollment_id: int, db: SessionDep, user: CurrentUser
):
    try:
        course_id = services.delete_enrollment(
            db, enrollment_id, user.role, user.student_id
        )
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from None
    enrolled = services.count_course_enrollments(db, course_id)
    ws.hub.broadcast_threadsafe(
        {
            "type": "enrollment.deleted",
            "courseId": course_id,
            "enrolled": enrolled,
        }
    )
    return Response(status_code=204)


@app.get(
    "/enrollments",
    response_model=list[EnrollmentDetail],
    summary="List all enrollments (admin only)",
    responses=problem.errors(401, 403),
)
def list_enrollments(db: SessionDep, _: AdminUser):
    return db.execute(enrollment_details()).all()


@app.get(
    "/courses/{course_id}/lessons",
    response_model=list[LessonAdminOut | LessonPublicOut],
    summary="List lessons of a course (public view hides drafts and file metadata)",
    responses=problem.errors(404),
)
def list_course_lessons(
    course_id: str, db: SessionDep, user: OptionalUser
):
    is_admin = user is not None and user.role == "admin"
    items = services.list_course_lessons(db, course_id, is_admin=is_admin)
    model = LessonAdminOut if is_admin else LessonPublicOut
    payload = [
        model.model_validate(item).model_dump(by_alias=True) for item in items
    ]
    return JSONResponse(content=payload)


@app.post(
    "/courses/{course_id}/lessons",
    response_model=LessonAdminOut,
    status_code=201,
    summary="Create a draft lesson for a course (admin only)",
    responses=problem.errors(401, 403, 404, 422),
)
def create_lesson(
    course_id: str, data: LessonCreateIn, db: SessionDep, _: AdminUser
):
    return services.create_lesson(
        db,
        course_id,
        title=data.title,
        description=data.description,
        duration_seconds=data.duration_seconds,
        position=data.position,
        is_preview=data.is_preview,
    )


@app.get(
    "/lessons/{lesson_id}",
    response_model=LessonDetailOut,
    summary="Get lesson details (enrolled, admin, or signed-in for preview lessons)",
    responses=problem.errors(401, 403, 404),
)
def get_lesson(lesson_id: int, db: SessionDep, user: CurrentUser):
    try:
        lesson = services.get_lesson_for_actor(
            db, lesson_id, role=user.role, student_id=user.student_id
        )
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from None
    return services.serialize_lesson_admin(lesson)


@app.put(
    "/lessons/{lesson_id}",
    response_model=LessonAdminOut,
    summary="Update lesson metadata (admin only)",
    responses=problem.errors(401, 403, 404, 422),
)
def update_lesson(
    lesson_id: int, data: LessonUpdateIn, db: SessionDep, _: AdminUser
):
    return services.update_lesson(
        db,
        lesson_id,
        title=data.title,
        description=data.description,
        duration_seconds=data.duration_seconds,
        position=data.position,
        is_preview=data.is_preview,
    )


@app.delete(
    "/lessons/{lesson_id}",
    status_code=204,
    summary="Delete a lesson, its progress, and its video file (admin only)",
    responses=problem.errors(401, 403, 404),
)
def delete_lesson(lesson_id: int, db: SessionDep, _: AdminUser):
    services.delete_lesson(db, lesson_id)
    return Response(status_code=204)


@app.put(
    "/lessons/{lesson_id}/video",
    response_model=LessonAdminOut,
    summary="Upload or replace a lesson video as a raw byte stream (admin only)",
    openapi_extra={"requestBody": {"required": True, "content": VIDEO_CONTENT}},
    responses=problem.errors(401, 403, 404, 413, 415),
)
async def upload_lesson_video(
    lesson_id: int,
    request: Request,
    db: SessionDep,
    _: AdminUser,
):
    # Verify lesson existence and admin role BEFORE reading the request body (SEC-14).
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")

    try:
        video_key, video_type, video_size = await video_storage.save_video_stream(
            request.stream()
        )
    except ClientDisconnect:
        raise services.ServiceError(
            "UNSUPPORTED_VIDEO_TYPE", "Upload was interrupted"
        ) from None

    old_video_key = lesson.video_key
    lesson.video_key = video_key
    lesson.video_type = video_type
    lesson.video_size = video_size
    try:
        services.commit(db)
    except Exception:
        # Never leave orphan video files behind if the database write fails (SEC-14).
        video_storage.delete_video_file(video_key)
        raise

    if old_video_key and old_video_key != video_key:
        video_storage.delete_video_file(old_video_key)

    db.refresh(lesson)
    return services.serialize_lesson_admin(lesson)


@app.get(
    "/lessons/{lesson_id}/video",
    response_class=StreamingResponse,
    summary="Stream a lesson video with HTTP Range support (200 / 206 / 416)",
    responses={
        200: {"content": VIDEO_CONTENT},
        206: {"content": VIDEO_CONTENT},
        **problem.errors(401, 403, 404, 416),
    },
)
def stream_lesson_video(
    lesson_id: int,
    request: Request,
    db: SessionDep,
    user: CurrentUser,
):
    try:
        lesson = services.get_lesson_for_actor(
            db, lesson_id, role=user.role, student_id=user.student_id
        )
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from None

    if not lesson.video_key or not lesson.video_type:
        raise services.ServiceError("VIDEO_NOT_FOUND", "Video not found")

    path = video_storage.resolve_video_path(lesson.video_key)
    if path is None or not path.is_file():
        logging.getLogger("course_catalog.video").error(
            "Missing video asset for lesson_id=%s", lesson_id
        )
        raise services.ServiceError("VIDEO_NOT_FOUND", "Video not found")

    file_size = path.stat().st_size
    media_type = video_storage.media_type_for(lesson.video_type)
    base_headers = {
        "Accept-Ranges": "bytes",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private",
    }

    range_header = request.headers.get("range")
    if range_header is None:
        return StreamingResponse(
            video_storage.iter_file_range(path, 0, file_size - 1),
            status_code=200,
            media_type=media_type,
            headers={**base_headers, "Content-Length": str(file_size)},
        )

    parsed = video_storage.parse_range_header(range_header, file_size)
    if parsed is None:
        return problem.problem(
            request,
            416,
            "Range Not Satisfiable",
            detail="Requested byte range is outside the video file",
            type=problem.BASE + "range-not-satisfiable",
            headers={"Content-Range": f"bytes */{file_size}"},
        )

    start, end = parsed
    content_length = end - start + 1
    return StreamingResponse(
        video_storage.iter_file_range(path, start, end),
        status_code=206,
        media_type=media_type,
        headers={
            **base_headers,
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Content-Length": str(content_length),
        },
    )


@app.put(
    "/lessons/{lesson_id}/progress",
    response_model=CourseProgressOut,
    summary="Mark or unmark a lesson as completed (enrolled students only)",
    responses=problem.errors(401, 403, 404, 422),
)
def update_lesson_progress(
    lesson_id: int,
    data: ProgressUpdateIn,
    db: SessionDep,
    user: CurrentUser,
):
    try:
        return services.set_lesson_progress(
            db,
            lesson_id,
            role=user.role,
            student_id=user.student_id,
            completed=data.completed,
        )
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from None


@app.get(
    "/courses/{course_id}/progress",
    response_model=CourseProgressOut,
    summary="Get the signed-in user's progress for a course",
    responses=problem.errors(401, 404),
)
def get_course_progress(
    course_id: str, db: SessionDep, user: CurrentUser
):
    return services.get_course_progress(db, course_id, user.student_id)


@app.get(
    "/stats/courses",
    response_model=list[CourseStats],
    summary="Get enrollment counts per course",
)
def course_stats(db: SessionDep):
    enrolled = func.count(Enrollment.id).label("enrolled")
    stmt = (
        select(Course.id.label("course_id"), enrolled)
        .outerjoin(Course.enrollments)
        .group_by(Course.id)
        .order_by(enrolled.desc(), Course.id)
    )
    return db.execute(stmt).all()


@app.get(
    "/students/{student_id}",
    response_model=StudentOut,
    summary="Get student details (owner or admin)",
    responses=problem.errors(401, 403, 404, 422),
)
def get_student(student_id: int, db: SessionDep, user: CurrentUser):
    if not can_access_student(user, student_id):
        raise HTTPException(403, "You can access only your own profile")
    student = db.get(Student, student_id)
    if student is None:
        raise services.ServiceError("STUDENT_NOT_FOUND", "Student not found")
    return student


@app.get(
    "/students/{student_id}/enrollments",
    response_model=list[EnrollmentDetail],
    summary="List enrollments of a student (owner or admin)",
    responses=problem.errors(401, 403, 404, 422),
)
def list_student_enrollments(student_id: int, db: SessionDep, user: CurrentUser):
    if not can_access_student(user, student_id):
        raise HTTPException(403, "You can access only your own enrollments")
    student = db.get(Student, student_id)
    if student is None:
        raise services.ServiceError("STUDENT_NOT_FOUND", "Student not found")
    stmt = enrollment_details().where(Enrollment.student_id == student_id)
    return db.execute(stmt).all()
