"""add level check constraint

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-06 14:21:32.757172

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_check_constraint(
        op.f('ck_courses_level_values'),
        'courses',
        "level IN ('beginner', 'intermediate', 'advanced')"
    )

def downgrade() -> None:
    op.drop_constraint(op.f('ck_courses_level_values'), 'courses', type_='check')