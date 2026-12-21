"""Add structured_content_json column to assessment_questions.

Revision ID: 0007_structured_content
Revises: 0006_stateful_sql
Create Date: 2026-12-17 12:30:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0007_structured_content"
down_revision: Union[str, None] = "0006_stateful_sql"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "assessment_questions",
        sa.Column(
            "structured_content_json",
            sa.Text(),
            nullable=False,
            server_default="{}",
        ),
    )


def downgrade() -> None:
    op.drop_column("assessment_questions", "structured_content_json")
