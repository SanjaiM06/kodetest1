"""ExecutionHistory ORM model for Judge0 code runs."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ExecutionHistory(Base):
    """Persists Python code submissions and Judge0 execution results."""

    __tablename__ = "execution_history"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    session_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("coding_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    language_id: Mapped[int] = mapped_column(Integer, default=71, nullable=False)
    source_code: Mapped[str] = mapped_column(Text, nullable=False)
    stdin: Mapped[str | None] = mapped_column(Text, nullable=True)
    stdout: Mapped[str | None] = mapped_column(Text, nullable=True)
    stderr: Mapped[str | None] = mapped_column(Text, nullable=True)
    compile_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    status_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status_description: Mapped[str | None] = mapped_column(String(100), nullable=True)
    execution_time: Mapped[str | None] = mapped_column(String(32), nullable=True)
    memory_kb: Mapped[int | None] = mapped_column(Integer, nullable=True)
    judge0_token: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="executions")
    session: Mapped["CodingSession | None"] = relationship(back_populates="executions")
