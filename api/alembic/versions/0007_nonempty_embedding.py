"""API-06, AI-05: reject empty PostgreSQL embedding arrays."""

from alembic import op

revision = "0007"
down_revision = "0006"
constraint = "course_embeddings_embedding_nonempty_check"


def replace_check(expression: str) -> None:
    op.drop_constraint(op.f(constraint), "course_embeddings", type_="check")
    op.create_check_constraint(op.f(constraint), "course_embeddings", expression)


def upgrade() -> None:
    # Only discard empty cache entries. Startup reindex rebuilds missing vectors.
    op.execute("DELETE FROM course_embeddings WHERE cardinality(embedding) = 0")
    replace_check("cardinality(embedding) > 0")


def downgrade() -> None:
    replace_check("array_length(embedding, 1) > 0")
