"""Pydantic schemas for Teacher & Student Assessment System (LeetCode-style + optional stdio)."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class FunctionParam(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    type: str = Field(default="Any", max_length=64)


class SqlColumnSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    type: str = Field(default="TEXT", max_length=32)


class SqlTableSchema(BaseModel):
    table_name: str = Field(..., min_length=1, max_length=64)
    columns: list[SqlColumnSchema] = Field(default_factory=list)
    sample_rows: list[list[Any]] = Field(default_factory=list)


class SqlTableSeed(BaseModel):
    table_name: str = Field(..., min_length=1, max_length=64)
    rows: list[list[Any]] = Field(default_factory=list)


class SqlExpectedTable(BaseModel):
    columns: list[str] = Field(default_factory=list)
    rows: list[list[Any]] = Field(default_factory=list)


class SqlValidationRule(BaseModel):
    type: Literal["table_exists", "column_exists", "row_count", "query_check"] = "table_exists"
    label: str = ""
    table_name: str = ""
    column_name: str = ""
    expected_count: int = 0
    query: str = ""
    expected: SqlExpectedTable | None = None
    require_order: bool = False
    points: float = Field(default=1.0, gt=0, le=1000)
    is_hidden: bool = False


class StructuredTableItem(BaseModel):
    title: str = "Table"
    kind: str = "records"  # "schema" | "records"
    columns: list[str] = Field(default_factory=list)
    rows: list[list[Any]] = Field(default_factory=list)


class StructuredPartItem(BaseModel):
    title: str = ""
    description: str = ""
    items: list[str] = Field(default_factory=list)


class StructuredContent(BaseModel):
    overview: list[str] = Field(default_factory=list)
    tables: list[StructuredTableItem] = Field(default_factory=list)
    parts: list[StructuredPartItem] = Field(default_factory=list)
    instructions: list[str] = Field(default_factory=list)


class TestCaseCreate(BaseModel):
    # Function-based mode fields
    input_args: Any = Field(default_factory=dict)
    expected_output: Any = None
    weight: float = Field(default=1.0, gt=0, le=1000)
    is_hidden: bool = True
    # Optional stdio mode fields
    input_data: str = ""
    # SQL mode fields
    sql_seed: list[SqlTableSeed] = Field(default_factory=list)
    sql_expected: SqlExpectedTable | None = None


class TestCaseResponse(BaseModel):
    id: str
    order_index: int
    input_data: str
    input_args: Any = Field(default_factory=dict)
    expected_output: Any = None
    sql_seed: list[SqlTableSeed] = Field(default_factory=list)
    sql_expected: SqlExpectedTable | None = None
    weight: float = 1.0
    is_hidden: bool


class PublicTestCaseView(BaseModel):
    """Public test case exposed to students (never includes hidden test cases)."""

    index: int
    input_args: Any = Field(default_factory=dict)
    expected_output: Any = None
    input_data: str = ""
    sql_seed: list[SqlTableSeed] = Field(default_factory=list)
    sql_expected: SqlExpectedTable | None = None


class QuestionCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    difficulty: Literal["Easy", "Medium", "Hard"] = "Medium"
    language: Literal["python", "sql"] = "python"
    description: str = ""
    problem_statement: str = ""
    input_format: str = ""
    output_format: str = ""
    constraints: str = ""
    sample_input: str = ""
    sample_output: str = ""
    execution_mode: Literal["function", "stdio"] = "function"
    function_name: str = Field(default="solve", min_length=1, max_length=128)
    function_params: list[FunctionParam] = Field(default_factory=list)
    return_type: str = Field(default="Any", max_length=64)
    starter_code: str = ""
    sql_schema: list[SqlTableSchema] = Field(default_factory=list)
    sql_execution_mode: Literal["read_only_query", "stateful_database_task"] = "read_only_query"
    sql_validation_rules: list[SqlValidationRule] = Field(default_factory=list)
    structured_content: StructuredContent | None = None
    sql_require_order: bool = False
    sql_time_limit_ms: int = Field(default=2000, ge=200, le=10000)
    points: int = Field(default=10, ge=1, le=1000)
    test_cases: list[TestCaseCreate] = Field(default_factory=list)


class QuestionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    difficulty: Literal["Easy", "Medium", "Hard"] | None = None
    language: Literal["python", "sql"] | None = None
    description: str | None = None
    problem_statement: str | None = None
    input_format: str | None = None
    output_format: str | None = None
    constraints: str | None = None
    sample_input: str | None = None
    sample_output: str | None = None
    execution_mode: Literal["function", "stdio"] | None = None
    function_name: str | None = Field(default=None, min_length=1, max_length=128)
    function_params: list[FunctionParam] | None = None
    return_type: str | None = None
    starter_code: str | None = None
    sql_schema: list[SqlTableSchema] | None = None
    sql_execution_mode: Literal["read_only_query", "stateful_database_task"] | None = None
    sql_validation_rules: list[SqlValidationRule] | None = None
    structured_content: StructuredContent | None = None
    sql_require_order: bool | None = None
    sql_time_limit_ms: int | None = Field(default=None, ge=200, le=10000)
    points: int | None = Field(default=None, ge=1, le=1000)
    test_cases: list[TestCaseCreate] | None = None


class QuestionReorderRequest(BaseModel):
    question_ids: list[str] = Field(..., min_length=1)


class QuestionResponseTeacher(BaseModel):
    id: str
    order_index: int
    title: str
    difficulty: str = "Medium"
    language: str = "python"
    description: str
    problem_statement: str
    input_format: str
    output_format: str
    constraints: str
    sample_input: str
    sample_output: str
    execution_mode: str = "function"
    function_name: str = "solve"
    function_params: list[FunctionParam] = Field(default_factory=list)
    return_type: str = "Any"
    starter_code: str = ""
    sql_schema: list[SqlTableSchema] = Field(default_factory=list)
    sql_execution_mode: str = "read_only_query"
    sql_validation_rules: list[SqlValidationRule] = Field(default_factory=list)
    structured_content: StructuredContent | None = None
    sql_require_order: bool = False
    sql_time_limit_ms: int = 2000
    points: int
    test_cases: list[TestCaseResponse] = Field(default_factory=list)


class QuestionResponseStudent(BaseModel):
    """Student-facing question schema: NEVER exposes hidden test cases."""

    id: str
    order_index: int
    title: str
    difficulty: str = "Medium"
    language: str = "python"
    description: str
    problem_statement: str
    input_format: str
    output_format: str
    constraints: str
    sample_input: str
    sample_output: str
    execution_mode: str = "function"
    function_name: str = "solve"
    function_params: list[FunctionParam] = Field(default_factory=list)
    return_type: str = "Any"
    starter_code: str = ""
    sql_schema: list[SqlTableSchema] = Field(default_factory=list)
    sql_execution_mode: str = "read_only_query"
    structured_content: StructuredContent | None = None
    sql_require_order: bool = False
    sql_time_limit_ms: int = 2000
    points: int
    public_test_cases: list[PublicTestCaseView] = Field(default_factory=list)


class AssessmentCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str = ""
    instructions: str = ""
    duration_minutes: int = Field(default=60, ge=1, le=600)
    sequential_navigation: bool = False
    violation_limit: int = Field(default=3, ge=1, le=20)
    violation_action: Literal["terminate", "cooldown"] = "terminate"
    show_results_immediately: bool = True
    starts_at: datetime | None = None
    ends_at: datetime | None = None


class AssessmentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    instructions: str | None = None
    duration_minutes: int | None = Field(default=None, ge=1, le=600)
    sequential_navigation: bool | None = None
    violation_limit: int | None = Field(default=None, ge=1, le=20)
    violation_action: Literal["terminate", "cooldown"] | None = None
    show_results_immediately: bool | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None


class AssessmentSummaryTeacher(BaseModel):
    id: str
    title: str
    description: str
    duration_minutes: int
    is_published: bool
    is_active: bool
    total_marks: int
    question_count: int
    participant_count: int
    access_code: str | None = None
    created_at: datetime


class AssessmentDetailTeacher(BaseModel):
    id: str
    title: str
    description: str
    instructions: str
    duration_minutes: int
    sequential_navigation: bool
    violation_limit: int
    violation_action: str
    show_results_immediately: bool
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    is_published: bool
    is_active: bool
    total_marks: int
    access_code: str | None = None
    questions: list[QuestionResponseTeacher] = Field(default_factory=list)
    created_at: datetime


class PublishAssessmentResponse(BaseModel):
    success: bool = True
    assessment_id: str
    access_code: str
    total_marks: int


class ExtractedQuestionDraft(BaseModel):
    title: str
    difficulty: Literal["Easy", "Medium", "Hard"] = "Medium"
    language: Literal["python", "sql", "needs_selection"] = "needs_selection"
    description: str = ""
    problem_statement: str = ""
    input_format: str = ""
    output_format: str = ""
    constraints: str = ""
    sample_input: str = ""
    sample_output: str = ""
    execution_mode: Literal["function", "stdio"] = "function"
    function_name: str = "solve"
    function_params: list[FunctionParam] = Field(default_factory=list)
    return_type: str = "Any"
    starter_code: str = ""
    sql_schema: list[SqlTableSchema] = Field(default_factory=list)
    sql_execution_mode: Literal["read_only_query", "stateful_database_task"] = "read_only_query"
    sql_validation_rules: list[SqlValidationRule] = Field(default_factory=list)
    structured_content: StructuredContent | None = None
    sql_require_order: bool = False
    points: int = 10
    test_cases: list[TestCaseCreate] = Field(default_factory=list)


class PdfExtractResponse(BaseModel):
    success: bool = True
    page_count: int
    extracted_questions: list[ExtractedQuestionDraft]
    warnings: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Student Join, Workspace, Execution, Violation & Leaderboard Schemas
# ---------------------------------------------------------------------------

class JoinAssessmentRequest(BaseModel):
    code: str = Field(..., min_length=8, max_length=8, pattern=r"^\d{8}$")


class JoinAssessmentResponse(BaseModel):
    assessment_id: str
    participant_id: str
    title: str
    description: str
    instructions: str
    question_count: int
    total_marks: int
    duration_minutes: int
    sequential_navigation: bool
    violation_limit: int
    violation_action: str
    status: str


class StudentSubmissionState(BaseModel):
    question_id: str
    source_code: str = ""
    last_stdout: str = ""
    last_stderr: str = ""
    status: str = "saved"
    passed_test_cases: int = 0
    total_test_cases: int = 0
    score: float = 0.0
    max_score: int = 0


class WorkspaceResponse(BaseModel):
    assessment_id: str
    participant_id: str
    title: str
    instructions: str
    duration_minutes: int
    remaining_seconds: int
    sequential_navigation: bool
    violation_limit: int
    violation_action: str
    violation_count: int
    status: str
    show_results_immediately: bool
    total_marks: int
    total_score: float
    questions: list[QuestionResponseStudent]
    submissions: dict[str, StudentSubmissionState]


class SaveAnswerRequest(BaseModel):
    source_code: str = Field(default="", max_length=100_000)


class RunQuestionCodeRequest(BaseModel):
    source_code: str = Field(..., min_length=1, max_length=100_000)
    stdin: str = Field(default="", max_length=50_000)


class PublicCaseRunResult(BaseModel):
    index: int
    input_args: Any = Field(default_factory=dict)
    expected_output: Any = None
    actual_output: Any = None
    expected_table: SqlExpectedTable | None = None
    actual_table: SqlExpectedTable | None = None
    execution_time_ms: int | None = None
    passed: bool
    stdout: str = ""
    error: str = ""
    error_line: int | None = None


class StatefulValidationResult(BaseModel):
    label: str
    type: str
    passed: bool
    points: float
    max_points: float
    details: str = ""


class StatefulTableSnapshot(BaseModel):
    table_name: str
    columns: list[str]
    rows: list[list[Any]]


class RunQuestionResponse(BaseModel):
    success: bool = True
    execution_mode: str = "function"
    status_description: str = "Accepted"
    time: str | None = None
    memory: int | None = None
    is_error: bool = False
    global_error: str = ""
    error_line: int | None = None
    passed_count: int = 0
    total_count: int = 0
    public_results: list[PublicCaseRunResult] = Field(default_factory=list)
    query_results: list[SqlExpectedTable] = Field(default_factory=list)
    stateful_tables: list[StatefulTableSnapshot] = Field(default_factory=list)
    statement_messages: list[str] = Field(default_factory=list)
    # Optional stdio fields
    stdout: str = ""
    stderr: str = ""
    compile_output: str = ""


class SubmitQuestionRequest(BaseModel):
    source_code: str = Field(..., min_length=1, max_length=100_000)


class SubmitQuestionResponse(BaseModel):
    success: bool = True
    question_id: str
    execution_mode: str = "function"
    status: str
    passed_test_cases: int
    total_test_cases: int
    hidden_passed: int = 0
    hidden_total: int = 0
    public_results: list[PublicCaseRunResult] = Field(default_factory=list)
    validation_results: list[StatefulValidationResult] = Field(default_factory=list)
    query_results: list[SqlExpectedTable] = Field(default_factory=list)
    stateful_tables: list[StatefulTableSnapshot] = Field(default_factory=list)
    statement_messages: list[str] = Field(default_factory=list)
    status_label: str = ""
    global_error: str = ""
    error_line: int | None = None
    score: float
    max_score: int
    last_stderr: str = ""
    total_score: float


class SubmitAssessmentResponse(BaseModel):
    success: bool = True
    status: str
    total_score: float
    max_score: int
    time_spent_seconds: int
    show_results_immediately: bool


class ViolationReportRequest(BaseModel):
    violation_type: str = Field(..., min_length=1, max_length=64)
    details: str = Field(default="", max_length=255)


class ViolationReportResponse(BaseModel):
    violation_count: int
    violation_limit: int
    action_taken: str  # "warning" | "terminated" | "cooldown"
    participant_status: str
    cooldown_seconds: int = 0


class StudentAttemptSummary(BaseModel):
    participant_id: str
    assessment_id: str
    title: str
    access_code: str | None = None
    status: str
    total_score: float
    max_score: int
    time_spent_seconds: int
    violation_count: int
    started_at: datetime | None = None
    submitted_at: datetime | None = None
    show_results_immediately: bool


class LeaderboardEntry(BaseModel):
    rank: int
    student_name: str
    total_score: float
    max_score: int
    time_spent_seconds: int
    submitted_at: datetime | None = None


class LeaderboardResponse(BaseModel):
    assessment_id: str
    title: str
    total_marks: int
    entries: list[LeaderboardEntry]


# ---------------------------------------------------------------------------
# Teacher Analytics & Individual Student Detail Schemas
# ---------------------------------------------------------------------------

class ParticipantSummary(BaseModel):
    participant_id: str
    student_id: int
    student_name: str
    student_email: str
    status: str
    total_score: float
    max_score: int
    time_spent_seconds: int
    violation_count: int
    started_at: datetime | None = None
    submitted_at: datetime | None = None


class TeacherAnalyticsResponse(BaseModel):
    assessment_id: str
    title: str
    access_code: str | None = None
    total_questions: int
    total_marks: int
    registered_count: int
    completed_count: int
    pending_count: int
    is_published: bool
    is_active: bool
    leaderboard: list[LeaderboardEntry]
    participants: list[ParticipantSummary]


class ViolationLogItem(BaseModel):
    id: str
    violation_type: str
    details: str
    occurred_at: datetime

    model_config = {"from_attributes": True}


class StudentQuestionResult(BaseModel):
    question_id: str
    question_title: str
    source_code: str
    passed_test_cases: int
    total_test_cases: int
    score: float
    max_score: int
    last_stdout: str
    last_stderr: str
    status: str


class StudentDetailResponse(BaseModel):
    participant_id: str
    student_id: int
    student_name: str
    student_email: str
    roll_number: str = ""
    status: str
    total_score: float
    max_score: int
    started_at: datetime | None = None
    submitted_at: datetime | None = None
    time_spent_seconds: int
    violation_count: int
    questions: list[StudentQuestionResult]
    violations: list[ViolationLogItem]
