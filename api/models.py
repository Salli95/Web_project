from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    REAL,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db import Base


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (
        CheckConstraint("credits > 0", name="credits"),
        CheckConstraint("likes >= 0", name="likes"),
        CheckConstraint(
            "level IN ('beginner', 'intermediate', 'advanced')", name="level"
        ),
        CheckConstraint("length(title) BETWEEN 3 AND 120", name="title_len"),
        CheckConstraint("length(description) <= 2000", name="description_len"),
        CheckConstraint(
            "length(id) <= 64 AND id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'",
            name="id_slug",
        ),
        Index("courses_level_idx", "level"),
        Index("courses_title_idx", "title"),
        Index("courses_is_elective_idx", "is_elective"),
        Index("courses_likes_idx", "likes"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    credits: Mapped[int] = mapped_column(Integer, nullable=False)
    is_elective: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    likes: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    level: Mapped[str] = mapped_column(Text, nullable=False)

    enrollments: Mapped[list["Enrollment"]] = relationship(
        back_populates="course", cascade="all, delete-orphan", passive_deletes=True
    )
    lessons: Mapped[list["Lesson"]] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Lesson.position, Lesson.id",
    )
    embedding: Mapped["CourseEmbedding | None"] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
        passive_deletes=True,
        uselist=False,
    )
    favorites: Mapped[list["Favorite"]] = relationship(
        back_populates="course", cascade="all, delete-orphan", passive_deletes=True
    )


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        CheckConstraint("length(name) >= 2", name="name"),
        CheckConstraint("email = lower(email)", name="email_lower"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(Text, unique=True, nullable=False)

    enrollments: Mapped[list["Enrollment"]] = relationship(
        back_populates="student", cascade="all, delete-orphan", passive_deletes=True
    )
    lesson_progress: Mapped[list["LessonProgress"]] = relationship(
        back_populates="student", cascade="all, delete-orphan", passive_deletes=True
    )
    favorites: Mapped[list["Favorite"]] = relationship(
        back_populates="student", cascade="all, delete-orphan", passive_deletes=True
    )
    comments: Mapped[list["LessonComment"]] = relationship(
        back_populates="student", cascade="all, delete-orphan", passive_deletes=True
    )


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("course_id", "student_id"),
        Index("enrollments_student_id_idx", "student_id"),
        Index("enrollments_course_id_idx", "course_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    course_id: Mapped[str] = mapped_column(
        Text, ForeignKey("courses.id", ondelete="RESTRICT"), nullable=False
    )
    student_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    course: Mapped["Course"] = relationship(back_populates="enrollments")
    student: Mapped["Student"] = relationship(back_populates="enrollments")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('student', 'admin')", name="role"),
        CheckConstraint("email = lower(email)", name="email_lower"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    email: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("'student'")
    )
    student_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("students.id", ondelete="SET NULL"), unique=True
    )


class Lesson(Base):
    __tablename__ = "lessons"
    __table_args__ = (
        CheckConstraint("position >= 1", name="position"),
        CheckConstraint("length(title) BETWEEN 3 AND 120", name="title_len"),
        CheckConstraint("length(description) <= 2000", name="description_len"),
        CheckConstraint(
            "duration_seconds BETWEEN 1 AND 21600", name="duration_seconds"
        ),
        CheckConstraint(
            "video_type IS NULL OR video_type IN ('mp4', 'webm')",
            name="video_type",
        ),
        CheckConstraint(
            "video_size IS NULL OR video_size > 0",
            name="video_size",
        ),
        CheckConstraint(
            "(video_key IS NULL AND video_type IS NULL AND video_size IS NULL) "
            "OR (video_key IS NOT NULL AND video_type IS NOT NULL AND video_size IS NOT NULL)",
            name="video_fields",
        ),
        UniqueConstraint("video_key"),
        Index("lessons_course_id_position_id_idx", "course_id", "position", "id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    course_id: Mapped[str] = mapped_column(
        Text, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("''")
    )
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    is_preview: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    video_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    video_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    video_size: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    course: Mapped["Course"] = relationship(back_populates="lessons")
    progress: Mapped[list["LessonProgress"]] = relationship(
        back_populates="lesson", cascade="all, delete-orphan", passive_deletes=True
    )
    comments: Mapped[list["LessonComment"]] = relationship(
        back_populates="lesson", cascade="all, delete-orphan", passive_deletes=True
    )


class LessonProgress(Base):
    __tablename__ = "lesson_progress"
    __table_args__ = (
        Index("lesson_progress_lesson_id_idx", "lesson_id"),
    )

    student_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("students.id", ondelete="CASCADE"), primary_key=True
    )
    lesson_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("lessons.id", ondelete="CASCADE"), primary_key=True
    )
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    student: Mapped["Student"] = relationship(back_populates="lesson_progress")
    lesson: Mapped["Lesson"] = relationship(back_populates="progress")


class CourseEmbedding(Base):
    __tablename__ = "course_embeddings"
    __table_args__ = (
        CheckConstraint(
            "array_length(embedding, 1) > 0", name="embedding_nonempty"
        ),
    )

    course_id: Mapped[str] = mapped_column(
        Text, ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True
    )
    model: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(ARRAY(REAL), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    course: Mapped["Course"] = relationship(back_populates="embedding")


class Favorite(Base):
    __tablename__ = "favorites"
    __table_args__ = (
        Index("favorites_course_id_idx", "course_id"),
    )

    student_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("students.id", ondelete="CASCADE"), primary_key=True
    )
    course_id: Mapped[str] = mapped_column(
        Text, ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    student: Mapped["Student"] = relationship(back_populates="favorites")
    course: Mapped["Course"] = relationship(back_populates="favorites")


class LessonComment(Base):
    __tablename__ = "lesson_comments"
    __table_args__ = (
        CheckConstraint(
            "length(btrim(text)) >= 1 AND length(text) <= 1000",
            name="text_len",
        ),
        Index("lesson_comments_lesson_id_created_at_idx", "lesson_id", "created_at"),
        Index("lesson_comments_student_id_idx", "student_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    lesson_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    lesson: Mapped["Lesson"] = relationship(back_populates="comments")
    student: Mapped["Student"] = relationship(back_populates="comments")
