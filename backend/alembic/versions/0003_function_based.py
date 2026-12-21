"""Add LeetCode-style function-based question and test-case columns.

Revision ID: 0003_function_based
Revises: 0002_assessment_system
Create Date: 2026-12-17 10:35:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003_function_based"
down_revision: Union[str, None] = "0002_assessment_system"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "assessment_questions",
        sa.Column("execution_mode", sa.String(length=16), nullable=False, server_default="function"),
    )
    op.add_column(
        "assessment_questions",
        sa.Column("function_name", sa.String(length=128), nullable=False, server_default="solve"),
    )
    op.add_column(
        "assessment_questions",
        sa.Column("function_params", sa.Text(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "assessment_questions",
        sa.Column("return_type", sa.String(length=64), nullable=False, server_default="Any"),
    )
    op.add_column(
        "assessment_questions",
        sa.Column("starter_code", sa.Text(), nullable=False, server_default=""),
    )

    op.add_column(
        "test_cases",
        sa.Column("input_args_json", sa.Text(), nullable=False, server_default="{}"),
    )
    op.add_column(
        "test_cases",
        sa.Column("expected_output_json", sa.Text(), nullable=False, server_default="null"),
    )
    op.add_column(
        "test_cases",
        sa.Column("weight", sa.Float(), nullable=False, server_default="1.0"),
    )


def downgrade() -> None:
    op.drop_column("test_cases", "weight")
    op.drop_column("test_cases", "expected_output_json")
    op.drop_column("test_cases", "input_args_json")

    op.drop_column("assessment_questions", "starter_code")
    op.drop_column("assessment_questions", "return_type")
    op.drop_column("assessment_questions", "function_params")
    op.drop_column("assessment_questions", "function_name")
    op.drop_column("assessment_questions", "execution_mode")
