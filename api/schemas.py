from datetime import datetime
from typing import Annotated, Literal

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

CourseLevel = Literal["beginner", "intermediate", "advanced"]
SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"


def validate_student_email(value: str) -> str:
    """Validate email syntax while allowing RFC 2606 .test domains (QA-02)."""
    try:
        return validate_email(
            value, check_deliverability=False, test_environment=True
        ).normalized
    except EmailNotValidError as exc:
        raise ValueError(str(exc)) from None


EmailAddress = Annotated[str, AfterValidator(validate_student_email)]


class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        validate_by_alias=True,
        from_attributes=True,
    )


class StrictCamelModel(CamelModel):
    """Rejects unknown client fields (e.g., likes or id on update) with 422."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        validate_by_alias=True,
        from_attributes=True,
        extra="forbid",
    )


class CourseOut(CamelModel):
    id: str
    title: str
    description: str
    credits: int
    is_elective: bool
    likes: int
    level: CourseLevel
    lessons_count: int = 0
    duration_seconds: int = 0
    enrolled_count: int = 0


class CourseFieldsIn(StrictCamelModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=2000)
    credits: int = Field(gt=0)
    level: CourseLevel
    is_elective: bool = False

    @field_validator("title")
    @classmethod
    def strip_and_validate_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not 3 <= len(cleaned) <= 120:
            raise ValueError("Title must be between 3 and 120 characters")
        return cleaned

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str) -> str:
        return value.strip()


class CourseCreateIn(CourseFieldsIn):
    id: str = Field(min_length=1, max_length=64, pattern=SLUG_PATTERN)


class CourseUpdateIn(CourseFieldsIn):
    pass


class StudentIn(CamelModel):
    name: str = Field(min_length=2)
    email: EmailAddress


class StudentOut(StudentIn):
    id: int


class EnrollmentIn(CamelModel):
    course_id: str
    student_id: int


class EnrollmentOut(CamelModel):
    id: int
    course_id: str
    student_id: int
    enrolled_at: datetime


class EnrollmentDetail(EnrollmentOut):
    course_title: str
    student_name: str


class CourseStats(CamelModel):
    course_id: str
    enrolled: int


class Token(BaseModel):
    """The field names are set by RFC 6749 (snake_case), an exception to camelCase."""

    access_token: str
    token_type: str = "bearer"


class RegisterIn(CamelModel):
    email: EmailAddress
    name: str = Field(min_length=2)
    password: str = Field(min_length=15, max_length=128)


class UserOut(CamelModel):
    id: int
    email: EmailAddress
    role: str
    student_id: int | None


class LessonCreateIn(StrictCamelModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=2000)
    duration_seconds: int = Field(ge=1, le=21600)
    position: int | None = Field(default=None, ge=1)
    is_preview: bool = False

    @field_validator("title")
    @classmethod
    def strip_and_validate_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not 3 <= len(cleaned) <= 120:
            raise ValueError("Title must be between 3 and 120 characters")
        return cleaned

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str) -> str:
        return value.strip()


class LessonUpdateIn(StrictCamelModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=2000)
    duration_seconds: int = Field(ge=1, le=21600)
    position: int = Field(ge=1)
    is_preview: bool = False

    @field_validator("title")
    @classmethod
    def strip_and_validate_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not 3 <= len(cleaned) <= 120:
            raise ValueError("Title must be between 3 and 120 characters")
        return cleaned

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str) -> str:
        return value.strip()


class LessonPublicOut(CamelModel):
    id: int
    position: int
    title: str
    duration_seconds: int
    is_preview: bool


class LessonAdminOut(LessonPublicOut):
    course_id: str
    description: str
    has_video: bool
    video_type: str | None = None
    video_size: int | None = None


class LessonDetailOut(LessonPublicOut):
    course_id: str
    description: str
    has_video: bool
    video_type: str | None = None
    video_size: int | None = None


class ProgressUpdateIn(StrictCamelModel):
    completed: bool


class CourseProgressOut(CamelModel):
    completed_lesson_ids: list[int]
    completed_lessons: int
    total_lessons: int
    percent: int
    next_lesson_id: int | None
