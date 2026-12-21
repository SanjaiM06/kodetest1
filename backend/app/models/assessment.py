"""Assessment, Question, TestCase, Participant, Submission, and ViolationLog ORM models."""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Assessment(Base):
    """Coding assessment created and managed by a teacher."""

    __tablename__ = "assessments"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    teacher_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    instructions: Mapped[str] = mapped_column(Text, default="", nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    sequential_navigation: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    violation_limit: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    violation_action: Mapped[str] = mapped_column(
        String(16), default="terminate", nullable=False
    )
    show_results_immediately: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    starts_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    ends_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_published: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False, index=True
    )
    total_marks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    access_code: Mapped["AssessmentAccessCode | None"] = relationship(
        back_populates="assessment",
        uselist=False,
        cascade="all, delete-orphan",
    )
    questions: Mapped[list["AssessmentQuestion"]] = relationship(
        back_populates="assessment",
        order_by="AssessmentQuestion.order_index",
        cascade="all, delete-orphan",
    )
    participants: Mapped[list["AssessmentParticipant"]] = relationship(
        back_populates="assessment",
        cascade="all, delete-orphan",
    )


class AssessmentAccessCode(Base):
    """Unique 8-digit numeric code assigned when an assessment is published."""

    __tablename__ = "assessment_access_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assessment_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("assessments.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    code: Mapped[str] = mapped_column(
        String(8), unique=True, nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    assessment: Mapped["Assessment"] = relationship(back_populates="access_code")


class AssessmentQuestion(Base):
    """Coding question belonging to an assessment."""

    __tablename__ = "assessment_questions"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    assessment_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    difficulty: Mapped[str] = mapped_column(
        String(16), default="Medium", server_default="Medium", nullable=False
    )
    language: Mapped[str] = mapped_column(
        String(16), default="python", server_default="python", nullable=False
    )
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    problem_statement: Mapped[str] = mapped_column(Text, default="", nullable=False)
    input_format: Mapped[str] = mapped_column(Text, default="", nullable=False)
    output_format: Mapped[str] = mapped_column(Text, default="", nullable=False)
    constraints: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sample_input: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sample_output: Mapped[str] = mapped_column(Text, default="", nullable=False)
    execution_mode: Mapped[str] = mapped_column(
        String(16), default="function", server_default="function", nullable=False
    )
    function_name: Mapped[str] = mapped_column(
        String(128), default="solve", server_default="solve", nullable=False
    )
    function_params: Mapped[str] = mapped_column(
        Text, default="[]", server_default="[]", nullable=False
    )
    return_type: Mapped[str] = mapped_column(
        String(64), default="Any", server_default="Any", nullable=False
    )
    starter_code: Mapped[str] = mapped_column(
        Text, default="", server_default="", nullable=False
    )
    sql_schema_json: Mapped[str] = mapped_column(
        Text, default="[]", server_default="[]", nullable=False
    )
    sql_execution_mode: Mapped[str] = mapped_column(
        String(32), default="read_only_query", server_default="read_only_query", nullable=False
    )
    sql_validation_rules_json: Mapped[str] = mapped_column(
        Text, default="[]", server_default="[]", nullable=False
    )
    structured_content_json: Mapped[str] = mapped_column(
        Text, default="{}", server_default="{}", nullable=False
    )
    sql_require_order: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    sql_time_limit_ms: Mapped[int] = mapped_column(
        Integer, default=2000, server_default="2000", nullable=False
    )
    points: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    assessment: Mapped["Assessment"] = relationship(back_populates="questions")
    test_cases: Mapped[list["TestCase"]] = relationship(
        back_populates="question",
        order_by="TestCase.order_index",
        cascade="all, delete-orphan",
    )


class TestCase(Base):
    """Hidden or sample test case used for automatic Judge0 evaluation."""

    __tablename__ = "test_cases"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    question_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("assessment_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    input_data: Mapped[str] = mapped_column(Text, default="", nullable=False)
    expected_output: Mapped[str] = mapped_column(Text, default="", nullable=False)
    input_args_json: Mapped[str] = mapped_column(
        Text, default="{}", server_default="{}", nullable=False
    )
    expected_output_json: Mapped[str] = mapped_column(
        Text, default="null", server_default="null", nullable=False
    )
    sql_seed_json: Mapped[str] = mapped_column(
        Text, default="[]", server_default="[]", nullable=False
    )
    sql_expected_json: Mapped[str] = mapped_column(
        Text, default="{}", server_default="{}", nullable=False
    )
    weight: Mapped[float] = mapped_column(
        Float, default=1.0, server_default="1.0", nullable=False
    )
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    question: Mapped["AssessmentQuestion"] = relationship(back_populates="test_cases")


class AssessmentParticipant(Base):
    """Tracks a student's participation, timing, score, and violations in an assessment."""

    __tablename__ = "assessment_participants"
    __table_args__ = (
        UniqueConstraint("assessment_id", "student_id", name="uq_assessment_student"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    assessment_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(32), default="joined", nullable=False, index=True
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    time_spent_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    max_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    violation_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    assessment: Mapped["Assessment"] = relationship(back_populates="participants")
    student: Mapped["User"] = relationship()
    submissions: Mapped[list["StudentSubmission"]] = relationship(
        back_populates="participant",
        cascade="all, delete-orphan",
    )
    violations: Mapped[list["ViolationLog"]] = relationship(
        back_populates="participant",
        order_by="ViolationLog.occurred_at",
        cascade="all, delete-orphan",
    )


class StudentSubmission(Base):
    """Stores auto-saved and evaluated Python code per participant & question."""

    __tablename__ = "student_submissions"
    __table_args__ = (
        UniqueConstraint("participant_id", "question_id", name="uq_participant_question"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    participant_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("assessment_participants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("assessment_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_code: Mapped[str] = mapped_column(Text, default="", nullable=False)
    last_stdout: Mapped[str] = mapped_column(Text, default="", nullable=False)
    last_stderr: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="saved", nullable=False)
    passed_test_cases: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_test_cases: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    max_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    execution_time: Mapped[str | None] = mapped_column(String(32), nullable=True)
    memory_kb: Mapped[int | None] = mapped_column(Integer, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    participant: Mapped["AssessmentParticipant"] = relationship(
        back_populates="submissions"
    )
    question: Mapped["AssessmentQuestion"] = relationship()


class ViolationLog(Base):
    """Records anti-cheating violations with timestamps during an assessment."""

    __tablename__ = "violation_logs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    participant_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("assessment_participants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    violation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    details: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    participant: Mapped["AssessmentParticipant"] = relationship(
        back_populates="violations"
    )
