"""add lessons, progress, embeddings, favorites, comments, and db constraints

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-21 21:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "0005"
down_revision: Union[str, Sequence[str], None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Normalize existing emails before adding lowercase CHECK constraints.
    op.execute("UPDATE students SET email = lower(email) WHERE email <> lower(email)")
    op.execute("UPDATE users SET email = lower(email) WHERE email <> lower(email)")

    # Align legacy constraint name from migration 0003 with NAMING_CONVENTION.
    op.drop_constraint(op.f("ck_courses_level_values"), "courses", type_="check")
    op.create_check_constraint(
        op.f("courses_level_check"),
        "courses",
        "level IN ('beginner', 'intermediate', 'advanced')",
    )
    op.create_check_constraint(
        op.f("courses_title_len_check"),
        "courses",
        "length(title) BETWEEN 3 AND 120",
    )
    op.create_check_constraint(
        op.f("courses_description_len_check"),
        "courses",
        "length(description) <= 2000",
    )
    op.create_check_constraint(
        op.f("courses_id_slug_check"),
        "courses",
        "length(id) <= 64 AND id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'",
    )
    op.create_index(op.f("courses_level_idx"), "courses", ["level"], unique=False)
    op.create_index(
        op.f("courses_is_elective_idx"), "courses", ["is_elective"], unique=False
    )
    op.create_index(op.f("courses_likes_idx"), "courses", ["likes"], unique=False)

    op.create_check_constraint(
        op.f("students_email_lower_check"),
        "students",
        "email = lower(email)",
    )
    op.create_check_constraint(
        op.f("users_email_lower_check"),
        "users",
        "email = lower(email)",
    )
    op.create_index(
        op.f("enrollments_course_id_idx"),
        "enrollments",
        ["course_id"],
        unique=False,
    )

    op.create_table(
        "lessons",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("course_id", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column(
            "description", sa.Text(), server_default=sa.text("''"), nullable=False
        ),
        sa.Column("duration_seconds", sa.Integer(), nullable=False),
        sa.Column(
            "is_preview",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("video_key", sa.Text(), nullable=True),
        sa.Column("video_type", sa.Text(), nullable=True),
        sa.Column("video_size", sa.BigInteger(), nullable=True),
        sa.CheckConstraint("position >= 1", name=op.f("lessons_position_check")),
        sa.CheckConstraint(
            "length(title) BETWEEN 3 AND 120", name=op.f("lessons_title_len_check")
        ),
        sa.CheckConstraint(
            "length(description) <= 2000", name=op.f("lessons_description_len_check")
        ),
        sa.CheckConstraint(
            "duration_seconds BETWEEN 1 AND 21600",
            name=op.f("lessons_duration_seconds_check"),
        ),
        sa.CheckConstraint(
            "video_type IS NULL OR video_type IN ('mp4', 'webm')",
            name=op.f("lessons_video_type_check"),
        ),
        sa.CheckConstraint(
            "video_size IS NULL OR video_size > 0",
            name=op.f("lessons_video_size_check"),
        ),
        sa.CheckConstraint(
            "(video_key IS NULL AND video_type IS NULL AND video_size IS NULL) "
            "OR (video_key IS NOT NULL AND video_type IS NOT NULL AND video_size IS NOT NULL)",
            name=op.f("lessons_video_fields_check"),
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("lessons_course_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("lessons_pkey")),
        sa.UniqueConstraint("video_key", name=op.f("lessons_video_key_key")),
    )
    op.create_index(
        op.f("lessons_course_id_position_id_idx"),
        "lessons",
        ["course_id", "position", "id"],
        unique=False,
    )

    op.create_table(
        "lesson_progress",
        sa.Column("student_id", sa.BigInteger(), nullable=False),
        sa.Column("lesson_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["lesson_id"],
            ["lessons.id"],
            name=op.f("lesson_progress_lesson_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["students.id"],
            name=op.f("lesson_progress_student_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "student_id", "lesson_id", name=op.f("lesson_progress_pkey")
        ),
    )
    op.create_index(
        op.f("lesson_progress_lesson_id_idx"),
        "lesson_progress",
        ["lesson_id"],
        unique=False,
    )

    op.create_table(
        "course_embeddings",
        sa.Column("course_id", sa.Text(), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("embedding", postgresql.ARRAY(sa.REAL()), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "array_length(embedding, 1) > 0",
            name=op.f("course_embeddings_embedding_nonempty_check"),
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("course_embeddings_course_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("course_id", name=op.f("course_embeddings_pkey")),
    )

    op.create_table(
        "favorites",
        sa.Column("student_id", sa.BigInteger(), nullable=False),
        sa.Column("course_id", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name=op.f("favorites_course_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["students.id"],
            name=op.f("favorites_student_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "student_id", "course_id", name=op.f("favorites_pkey")
        ),
    )
    op.create_index(
        op.f("favorites_course_id_idx"),
        "favorites",
        ["course_id"],
        unique=False,
    )

    op.create_table(
        "lesson_comments",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("lesson_id", sa.BigInteger(), nullable=False),
        sa.Column("student_id", sa.BigInteger(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(btrim(text)) >= 1 AND length(text) <= 1000",
            name=op.f("lesson_comments_text_len_check"),
        ),
        sa.ForeignKeyConstraint(
            ["lesson_id"],
            ["lessons.id"],
            name=op.f("lesson_comments_lesson_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["students.id"],
            name=op.f("lesson_comments_student_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("lesson_comments_pkey")),
    )
    op.create_index(
        op.f("lesson_comments_lesson_id_created_at_idx"),
        "lesson_comments",
        ["lesson_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("lesson_comments_student_id_idx"),
        "lesson_comments",
        ["student_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        op.f("lesson_comments_student_id_idx"), table_name="lesson_comments"
    )
    op.drop_index(
        op.f("lesson_comments_lesson_id_created_at_idx"),
        table_name="lesson_comments",
    )
    op.drop_table("lesson_comments")

    op.drop_index(op.f("favorites_course_id_idx"), table_name="favorites")
    op.drop_table("favorites")

    op.drop_table("course_embeddings")

    op.drop_index(
        op.f("lesson_progress_lesson_id_idx"), table_name="lesson_progress"
    )
    op.drop_table("lesson_progress")

    op.drop_index(
        op.f("lessons_course_id_position_id_idx"), table_name="lessons"
    )
    op.drop_table("lessons")

    op.drop_index(op.f("enrollments_course_id_idx"), table_name="enrollments")
    op.drop_constraint(op.f("users_email_lower_check"), "users", type_="check")
    op.drop_constraint(
        op.f("students_email_lower_check"), "students", type_="check"
    )

    op.drop_index(op.f("courses_likes_idx"), table_name="courses")
    op.drop_index(op.f("courses_is_elective_idx"), table_name="courses")
    op.drop_index(op.f("courses_level_idx"), table_name="courses")
    op.drop_constraint(op.f("courses_id_slug_check"), "courses", type_="check")
    op.drop_constraint(
        op.f("courses_description_len_check"), "courses", type_="check"
    )
    op.drop_constraint(op.f("courses_title_len_check"), "courses", type_="check")
    op.drop_constraint(op.f("courses_level_check"), "courses", type_="check")
    op.create_check_constraint(
        op.f("ck_courses_level_values"),
        "courses",
        "level IN ('beginner', 'intermediate', 'advanced')",
    )
