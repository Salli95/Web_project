from datetime import datetime
from typing import Annotated

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


def _validate_email(value: str) -> str:
    """Validate email syntax while allowing RFC 2606 .test domains (QA-02)."""
    try:
        return validate_email(
            value, check_deliverability=False, test_environment=True
        ).normalized
    except EmailNotValidError as exc:
        raise ValueError(str(exc)) from None


EmailAddress = Annotated[str, AfterValidator(_validate_email)]


class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        validate_by_alias=True,
        from_attributes=True,
    )


class CourseOut(CamelModel):
    id: str
    title: str
    description: str
    credits: int
    is_elective: bool
    likes: int
    level: str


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
