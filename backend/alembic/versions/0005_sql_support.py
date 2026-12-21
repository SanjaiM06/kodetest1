"""Add SQLite SQL language support columns to assessment_questions and test_cases.

Revision ID: 0005_sql_support
Revises: 0004_question_difficulty
Create Date: 2026-12-17 11:45:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005_sql_support"
down_revision: Union[str, None] = "0004_question_difficulty"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "assessment_questions",
        sa.Column("language", sa.String(length=16), nullable=False, server_default="python"),
    )
    op.add_column(
        "assessment_questions",
        sa.Column("sql_schema_json", sa.Text(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "assessment_questions",
        sa.Column(
            "sql_require_order",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "assessment_questions",
        sa.Column("sql_time_limit_ms", sa.Integer(), nullable=False, server_default="2000"),
    )

    op.add_column(
        "test_cases",
        sa.Column("sql_seed_json", sa.Text(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "test_cases",
        sa.Column("sql_expected_json", sa.Text(), nullable=False, server_default="{}"),
    )


def downgrade() -> None:
    op.drop_column("test_cases", "sql_expected_json")
    op.drop_column("test_cases", "sql_seed_json")

    op.drop_column("assessment_questions", "sql_time_limit_ms")
    op.drop_column("assessment_questions", "sql_require_order")
    op.drop_column("assessment_questions", "sql_schema_json")
    op.drop_column("assessment_questions", "language")
