"""Add stateful SQL execution mode and validation rules columns.

Revision ID: 0006_stateful_sql
Revises: 0005_sql_support
Create Date: 2026-12-17 12:05:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0006_stateful_sql"
down_revision: Union[str, None] = "0005_sql_support"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "assessment_questions",
        sa.Column(
            "sql_execution_mode",
            sa.String(length=32),
            nullable=False,
            server_default="read_only_query",
        ),
    )
    op.add_column(
        "assessment_questions",
        sa.Column(
            "sql_validation_rules_json",
            sa.Text(),
            nullable=False,
            server_default="[]",
        ),
    )


def downgrade() -> None:
    op.drop_column("assessment_questions", "sql_validation_rules_json")
    op.drop_column("assessment_questions", "sql_execution_mode")
