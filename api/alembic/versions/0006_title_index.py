"""API-06: support the catalog title sort."""
from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade() -> None:
    op.create_index("courses_title_idx", "courses", ["title"])


def downgrade() -> None:
    op.drop_index("courses_title_idx", table_name="courses")
