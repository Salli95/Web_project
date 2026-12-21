from collections import defaultdict
from datetime import datetime
from typing import Annotated

import strawberry
from fastapi import Depends
from graphql import GraphQLError
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from strawberry.dataloader import DataLoader
from strawberry.extensions import (
    DisableIntrospection,
    MaskErrors,
    MaxAliasesLimiter,
    QueryDepthLimiter,
)
from strawberry.fastapi import BaseContext, GraphQLRouter
from strawberry.permission import BasePermission
from strawberry.types import Info

import services
import ws
from auth import can_access_student, get_optional_user
from config import settings
from db import get_db
from models import Course, Enrollment, Lesson, LessonProgress, Student, User


def check_limit(limit: int) -> int:
    if not 1 <= limit <= 100:
        raise GraphQLError("limit must be between 1 and 100")
    return limit


def parse_id(value: strawberry.ID) -> int:
    try:
        return int(value)
    except (ValueError, TypeError):
        raise GraphQLError(f"Invalid ID: {value!r}") from None


def should_mask(error: GraphQLError) -> bool:
    """Hide unexpected exceptions; our GraphQLError and query errors stay visible."""
    original = error.original_error
    return original is not None and not isinstance(original, GraphQLError)


def batch_loader(db: Session, column, many: bool = False) -> DataLoader:
    model = column.class_

    async def load(keys: list) -> list:
        rows = db.scalars(select(model).where(column.in_(keys))).all()
        groups = defaultdict(list)
        for row in rows:
            groups[getattr(row, column.key)].append(row)
        if many:
            return [groups[key] for key in keys]
        return [groups[key][0] if groups[key] else None for key in keys]

    return DataLoader(load_fn=load)


def published_lessons_loader(db: Session) -> DataLoader:
    async def load(course_ids: list[str]) -> list[list[Lesson]]:
        rows = db.scalars(
            select(Lesson)
            .where(
                Lesson.course_id.in_(course_ids),
                Lesson.video_key.is_not(None),
            )
            .order_by(Lesson.position, Lesson.id)
        ).all()
        groups: dict[str, list[Lesson]] = defaultdict(list)
        for row in rows:
            groups[row.course_id].append(row)
        return [groups[cid] for cid in course_ids]

    return DataLoader(load_fn=load)


def enrollment_counts_loader(db: Session) -> DataLoader:
    async def load(course_ids: list[str]) -> list[int]:
        rows = db.execute(
            select(Enrollment.course_id, func.count(Enrollment.id))
            .where(Enrollment.course_id.in_(course_ids))
            .group_by(Enrollment.course_id)
        ).all()
        counts = {cid: int(cnt) for cid, cnt in rows}
        return [counts.get(cid, 0) for cid in course_ids]

    return DataLoader(load_fn=load)


def completed_lessons_loader(db: Session) -> DataLoader:
    async def load(student_ids: list[int]) -> list[set[int]]:
        rows = db.execute(
            select(LessonProgress.student_id, LessonProgress.lesson_id).where(
                LessonProgress.student_id.in_(student_ids)
            )
        ).all()
        groups: dict[int, set[int]] = defaultdict(set)
        for sid, lid in rows:
            groups[int(sid)].add(int(lid))
        return [groups[int(sid)] for sid in student_ids]

    return DataLoader(load_fn=load)


class Context(BaseContext):
    """Per request: the session, the user, and the loaders live for one request."""

    def __init__(self, db: Session, user: User | None):
        super().__init__()
        self.db = db
        self.user = user
        self.course = batch_loader(db, Course.id)
        self.student = batch_loader(db, Student.id)
        self.enrollments_of_course = batch_loader(db, Enrollment.course_id, many=True)
        self.enrollments_of_student = batch_loader(db, Enrollment.student_id, many=True)
        self.published_lessons = published_lessons_loader(db)
        self.enrollment_counts = enrollment_counts_loader(db)
        self.completed_lessons = completed_lessons_loader(db)


def get_context(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User | None, Depends(get_optional_user)],
) -> Context:
    return Context(db, user)


class IsAuthenticated(BasePermission):
    message = "Authentication required"

    def has_permission(self, source, info: Info, **kwargs) -> bool:
        return info.context.user is not None


class IsAdmin(BasePermission):
    message = "Admin role required"

    def has_permission(self, source, info: Info, **kwargs) -> bool:
        user = info.context.user
        return user is not None and user.role == "admin"


class IsSelfOrAdmin(BasePermission):
    """For Student fields: source is the student row itself."""

    message = "Not allowed to read this field"

    def has_permission(self, source, info: Info, **kwargs) -> bool:
        user = info.context.user
        return user is not None and can_access_student(user, int(source.id))


class IsEnrollmentOwnerOrAdmin(BasePermission):
    """For Enrollment fields: source is the enrollment row itself."""

    message = "Not allowed to read this progress"

    def has_permission(self, source, info: Info, **kwargs) -> bool:
        user = info.context.user
        return user is not None and can_access_student(
            user, int(source.student_id)
        )


@strawberry.type(name="PublicLesson")
class PublicLessonType:
    id: strawberry.ID
    position: int
    title: str
    duration_seconds: int
    is_preview: bool


@strawberry.type(name="Progress")
class ProgressType:
    completed_lesson_ids: list[strawberry.ID]
    completed_lessons: int
    total_lessons: int
    percent: int
    next_lesson_id: strawberry.ID | None


@strawberry.type(name="User")
class UserType:
    id: strawberry.ID
    email: str
    role: str


@strawberry.type(name="Course")
class CourseType:
    id: strawberry.ID
    title: str
    description: str
    credits: int
    is_elective: bool
    likes: int
    level: str

    @strawberry.field
    async def enrolled_count(self, info: Info) -> int:
        return await info.context.enrollment_counts.load(self.id)

    @strawberry.field
    async def lessons(self, info: Info) -> list[PublicLessonType]:
        return await info.context.published_lessons.load(self.id)

    @strawberry.field
    async def lessons_count(self, info: Info) -> int:
        items = await info.context.published_lessons.load(self.id)
        return len(items)

    @strawberry.field
    async def duration_seconds(self, info: Info) -> int:
        items = await info.context.published_lessons.load(self.id)
        return sum(int(item.duration_seconds) for item in items)

    @strawberry.field(permission_classes=[IsAdmin])
    async def enrollments(self, info: Info) -> list["EnrollmentType"]:
        return await info.context.enrollments_of_course.load(self.id)


@strawberry.type(name="Student")
class StudentType:
    id: strawberry.ID
    name: str
    email: str | None = strawberry.field(permission_classes=[IsSelfOrAdmin])

    @strawberry.field(permission_classes=[IsSelfOrAdmin])
    async def enrollments(self, info: Info) -> list["EnrollmentType"]:
        return await info.context.enrollments_of_student.load(int(self.id))


@strawberry.type(name="Enrollment")
class EnrollmentType:
    id: strawberry.ID
    enrolled_at: datetime
    course_id: strawberry.Private[str]
    student_id: strawberry.Private[int]

    @strawberry.field
    async def course(self, info: Info) -> CourseType:
        return await info.context.course.load(self.course_id)

    @strawberry.field
    async def student(self, info: Info) -> StudentType:
        return await info.context.student.load(self.student_id)

    @strawberry.field(permission_classes=[IsEnrollmentOwnerOrAdmin])
    async def progress(self, info: Info) -> ProgressType:
        published = await info.context.published_lessons.load(self.course_id)
        completed_set = await info.context.completed_lessons.load(
            int(self.student_id)
        )
        data = services.compute_progress(
            [int(lesson.id) for lesson in published], completed_set
        )
        return ProgressType(
            completed_lesson_ids=[
                strawberry.ID(str(lid))
                for lid in data["completed_lesson_ids"]
            ],
            completed_lessons=data["completed_lessons"],
            total_lessons=data["total_lessons"],
            percent=data["percent"],
            next_lesson_id=(
                strawberry.ID(str(data["next_lesson_id"]))
                if data["next_lesson_id"] is not None
                else None
            ),
        )


@strawberry.type
class UserError:
    code: str
    message: str


@strawberry.input
class EnrollInput:
    course_id: strawberry.ID
    student_id: strawberry.ID


@strawberry.type
class EnrollPayload:
    enrollment: EnrollmentType | None = None
    user_errors: list[UserError] = strawberry.field(default_factory=list)


@strawberry.type
class LikePayload:
    course: CourseType | None = None
    user_errors: list[UserError] = strawberry.field(default_factory=list)


@strawberry.input
class CreateStudentInput:
    name: str
    email: str


@strawberry.type
class CreateStudentPayload:
    student: StudentType | None = None
    user_errors: list[UserError] = strawberry.field(default_factory=list)


def as_user_errors(err: services.ServiceError) -> list[UserError]:
    return [UserError(code=err.code, message=err.message)]


@strawberry.type
class Query:
    @strawberry.field
    def courses(
        self, info: Info, is_elective: bool | None = None, limit: int = 20
    ) -> list[CourseType]:
        stmt = (
            select(Course)
            .order_by(Course.likes.desc(), Course.id)
            .limit(check_limit(limit))
        )
        if is_elective is not None:
            stmt = stmt.where(Course.is_elective == is_elective)
        return info.context.db.scalars(stmt).all()

    @strawberry.field
    def course(self, info: Info, id: strawberry.ID) -> CourseType | None:
        return info.context.db.get(Course, id)

    @strawberry.field(permission_classes=[IsAuthenticated])
    def me(self, info: Info) -> UserType:
        return info.context.user

    @strawberry.field(permission_classes=[IsAdmin])
    def students(self, info: Info, limit: int = 20) -> list[StudentType]:
        stmt = (
            select(Student)
            .order_by(Student.id)
            .limit(check_limit(limit))
        )
        return info.context.db.scalars(stmt).all()

    @strawberry.field(permission_classes=[IsAuthenticated])
    def student(self, info: Info, id: strawberry.ID) -> StudentType | None:
        student_id = parse_id(id)
        if not can_access_student(info.context.user, student_id):
            raise GraphQLError("Not allowed to read this student")
        return info.context.db.get(Student, student_id)

    @strawberry.field(permission_classes=[IsAdmin])
    def enrollments(self, info: Info, limit: int = 20) -> list[EnrollmentType]:
        stmt = (
            select(Enrollment)
            .order_by(Enrollment.id)
            .limit(check_limit(limit))
        )
        return info.context.db.execute(stmt).scalars().all()


@strawberry.type
class Mutation:
    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def enroll(self, info: Info, input: EnrollInput) -> EnrollPayload:
        student_id = parse_id(input.student_id)
        if not can_access_student(info.context.user, student_id):
            raise GraphQLError("You can enroll only yourself")
        try:
            enrollment = services.enroll(
                info.context.db, input.course_id, student_id
            )
            enrolled = services.count_course_enrollments(
                info.context.db, input.course_id
            )
            ws.hub.broadcast_threadsafe(
                {
                    "type": "enrollment.created",
                    "courseId": input.course_id,
                    "enrolled": enrolled,
                }
            )
            return EnrollPayload(enrollment=enrollment)
        except services.ServiceError as err:
            return EnrollPayload(user_errors=as_user_errors(err))

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def like_course(self, info: Info, id: strawberry.ID) -> LikePayload:
        try:
            course = services.like_course(info.context.db, id)
            ws.hub.broadcast_threadsafe(
                {
                    "type": "course.liked",
                    "courseId": course.id,
                    "likes": course.likes,
                }
            )
            return LikePayload(course=course)
        except services.ServiceError as err:
            return LikePayload(user_errors=as_user_errors(err))

    @strawberry.mutation(permission_classes=[IsAdmin])
    def create_student(
        self, info: Info, input: CreateStudentInput
    ) -> CreateStudentPayload:
        try:
            student = services.create_student(
                info.context.db, input.name, input.email
            )
            return CreateStudentPayload(student=student)
        except services.ServiceError as err:
            return CreateStudentPayload(user_errors=as_user_errors(err))


extensions = [
    QueryDepthLimiter(max_depth=5),
    MaxAliasesLimiter(max_alias_count=10),
    MaskErrors(should_mask_error=should_mask),
]
if not settings.introspection_enabled:
    extensions.append(DisableIntrospection())

schema = strawberry.Schema(
    query=Query, mutation=Mutation, extensions=extensions
)
graphql_app = GraphQLRouter(
    schema,
    context_getter=get_context,
    graphql_ide=None if settings.is_production else "graphiql",
)
