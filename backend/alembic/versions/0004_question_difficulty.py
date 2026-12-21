"""Add difficulty column to assessment_questions.

Revision ID: 0004_question_difficulty
Revises: 0003_function_based
Create Date: 2026-12-17 11:05:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004_question_difficulty"
down_revision: Union[str, None] = "0003_function_based"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "assessment_questions",
        sa.Column("difficulty", sa.String(length=16), nullable=False, server_default="Medium"),
    )


def downgrade() -> None:
    op.drop_column("assessment_questions", "difficulty")
