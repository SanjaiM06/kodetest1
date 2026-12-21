"""Student assessment joining, auto-save, Judge0 LeetCode/stdio evaluation, and violations."""

import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.exceptions import AppError, BadRequestError, CooldownActiveError, ForbiddenError
from app.models.assessment import (
    Assessment,
    AssessmentAccessCode,
    AssessmentParticipant,
    AssessmentQuestion,
    StudentSubmission,
    ViolationLog,
)
from app.models.user import User
from app.schemas.assessment import (
    FunctionParam,
    JoinAssessmentResponse,
    PublicCaseRunResult,
    PublicTestCaseView,
    QuestionResponseStudent,
    RunQuestionResponse,
    SqlColumnSchema,
    SqlExpectedTable,
    SqlTableSchema,
    SqlTableSeed,
    StatefulTableSnapshot,
    StatefulValidationResult,
    StructuredContent,
    StudentAttemptSummary,
    StudentSubmissionState,
    SubmitAssessmentResponse,
    SubmitQuestionResponse,
    ViolationReportResponse,
    WorkspaceResponse,
)
from app.services.content_parser import parse_structured_content
from app.services.cooldown_service import apply_session_end_cooldowns, get_effective_cooldown
from app.services.harness_service import extract_error_line, run_function_test_cases
from app.services.judge0_service import execute_python_via_judge0
from app.services.sql_execution_service import execute_stateful_sql_script, run_sql_test_cases


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


from app.services.assessment_service import parse_json_safe as _parse_json_safe


def _normalize_output(text: str) -> str:
    return "\n".join(line.rstrip() for line in (text or "").replace("\r\n", "\n").splitlines()).strip()


def _build_stateful_run_response(res) -> RunQuestionResponse:
    return RunQuestionResponse(
        success=True,
        execution_mode="sql_stateful",
        status_description="Executed" if not res.error else res.error.split(":")[0],
        time=f"{res.execution_time_ms / 1000.0:.3f}",
        is_error=bool(res.error),
        global_error=res.error,
        error_line=res.error_line,
        query_results=[
            SqlExpectedTable(columns=t.columns, rows=t.rows) for t in res.query_results
        ],
        stateful_tables=[
            StatefulTableSnapshot(table_name=t.table_name, columns=t.columns, rows=t.rows)
            for t in res.final_tables
        ],
        statement_messages=res.statement_messages,
    )


def _format_submit_status_label(
    score: float,
    max_points: int,
    total_count: int,
    error_text: str = "",
    is_stateful_sql: bool = False,
) -> str:
    if error_text:
        return (
            f"Runtime Error – {score:g}/{max_points} points"
            if score > 0 and not is_stateful_sql
            else "Runtime Error"
        )
    if is_stateful_sql and total_count == 0:
        return f"Configuration Error – 0/{max_points} points (No validation rules configured)"
    if (total_count > 0 or not is_stateful_sql) and max_points > 0 and score >= max_points:
        return f"Accepted – {score:g}/{max_points} points"
    if score > 0:
        return f"Partially Accepted – {score:g}/{max_points} points"
    return f"Wrong Answer – 0/{max_points} points"


def _serialize_question_student(q: AssessmentQuestion) -> QuestionResponseStudent:
    raw_params = _parse_json_safe(q.function_params, [])
    params = [
        FunctionParam(name=p["name"], type=p.get("type", "Any"))
        if isinstance(p, dict)
        else FunctionParam(name=str(p), type="Any")
        for p in raw_params
    ]
    raw_schema = _parse_json_safe(getattr(q, "sql_schema_json", "[]"), [])
    sql_schema = [
        SqlTableSchema(
            table_name=t.get("table_name", ""),
            columns=[SqlColumnSchema(**c) for c in t.get("columns", []) if c.get("name")],
            sample_rows=t.get("sample_rows", []),
        )
        for t in raw_schema
        if t.get("table_name")
    ]
    public_tcs = []
    for idx, tc in enumerate(q.test_cases):
        if tc.is_hidden:
            continue
        raw_seed = _parse_json_safe(getattr(tc, "sql_seed_json", "[]"), [])
        raw_exp = _parse_json_safe(getattr(tc, "sql_expected_json", "{}"), {})
        public_tcs.append(
            PublicTestCaseView(
                index=idx,
                input_args=_parse_json_safe(tc.input_args_json, {}),
                expected_output=_parse_json_safe(tc.expected_output_json, tc.expected_output),
                input_data=tc.input_data,
                sql_seed=[SqlTableSeed(**s) for s in raw_seed if s.get("table_name")],
                sql_expected=SqlExpectedTable(**raw_exp) if raw_exp else None,
            )
        )
    raw_sc = _parse_json_safe(getattr(q, "structured_content_json", "{}"), {})
    if raw_sc and (raw_sc.get("overview") or raw_sc.get("tables") or raw_sc.get("parts") or raw_sc.get("instructions")):
        structured = StructuredContent(**raw_sc)
    else:
        structured = StructuredContent(**parse_structured_content(q.problem_statement, q.description, q.constraints))
    return QuestionResponseStudent(
        id=q.id,
        order_index=q.order_index,
        title=q.title,
        difficulty=getattr(q, "difficulty", "Medium") or "Medium",
        language=getattr(q, "language", "python") or "python",
        description=q.description,
        problem_statement=q.problem_statement,
        input_format=q.input_format,
        output_format=q.output_format,
        constraints=q.constraints,
        sample_input=q.sample_input,
        sample_output=q.sample_output,
        execution_mode=q.execution_mode,
        function_name=q.function_name,
        function_params=params,
        return_type=q.return_type,
        starter_code=q.starter_code,
        sql_schema=sql_schema,
        sql_execution_mode=getattr(q, "sql_execution_mode", "read_only_query") or "read_only_query",
        structured_content=structured,
        sql_require_order=bool(getattr(q, "sql_require_order", False)),
        sql_time_limit_ms=int(getattr(q, "sql_time_limit_ms", 2000) or 2000),
        points=q.points,
        public_test_cases=public_tcs,
    )


def _compute_remaining_seconds(assessment: Assessment, participant: AssessmentParticipant) -> int:
    if participant.started_at is None:
        return assessment.duration_minutes * 60
    elapsed = int((datetime.now(timezone.utc) - _ensure_utc(participant.started_at)).total_seconds())
    return max(0, assessment.duration_minutes * 60 - elapsed)


def _finalize_participant(
    db: Session,
    assessment: Assessment,
    participant: AssessmentParticipant,
    status: str,
) -> AssessmentParticipant:
    now = datetime.now(timezone.utc)
    participant.status = status
    if participant.submitted_at is None:
        participant.submitted_at = now
    if participant.started_at is not None:
        elapsed = int((now - _ensure_utc(participant.started_at)).total_seconds())
        participant.time_spent_seconds = min(assessment.duration_minutes * 60, max(0, elapsed))
    participant.total_score = round(
        sum(float(s.score) for s in participant.submissions), 2
    )
    participant.max_score = assessment.total_marks
    db.commit()
    db.refresh(participant)
    return participant


def _get_active_participant(
    db: Session, assessment_id: str, student: User
) -> tuple[Assessment, AssessmentParticipant]:
    assessment = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    if assessment is None:
        raise AppError("Assessment not found.", status_code=404)

    participant = (
        db.query(AssessmentParticipant)
        .filter(
            AssessmentParticipant.assessment_id == assessment.id,
            AssessmentParticipant.student_id == student.id,
        )
        .first()
    )
    if participant is None:
        raise ForbiddenError("You have not joined this assessment.")
    return assessment, participant


def _assert_in_progress(
    db: Session, assessment: Assessment, participant: AssessmentParticipant
) -> None:
    if participant.status in {"submitted", "terminated_violation", "timed_out"}:
        raise ForbiddenError(f"Assessment already ended ({participant.status}).")
    if participant.status != "in_progress":
        raise ForbiddenError("Start the assessment first.")
    if _compute_remaining_seconds(assessment, participant) <= 0:
        _finalize_participant(db, assessment, participant, "timed_out")
        raise ForbiddenError("Assessment time has expired. Your answers have been submitted.")


def join_assessment_by_code(
    db: Session, student: User, code: str
) -> JoinAssessmentResponse:
    access = (
        db.query(AssessmentAccessCode)
        .filter(AssessmentAccessCode.code == code.strip())
        .first()
    )
    if access is None or not access.is_active:
        raise AppError("Invalid or inactive 8-digit assessment code.", status_code=404)

    assessment = access.assessment
    if not assessment.is_published or not assessment.is_active:
        raise ForbiddenError("This assessment is currently closed or unpublished.")

    now = datetime.now(timezone.utc)
    if assessment.starts_at and now < _ensure_utc(assessment.starts_at):
        raise ForbiddenError("This assessment has not started yet.")
    if assessment.ends_at and now > _ensure_utc(assessment.ends_at):
        raise ForbiddenError("This assessment window has closed.")

    participant = (
        db.query(AssessmentParticipant)
        .filter(
            AssessmentParticipant.assessment_id == assessment.id,
            AssessmentParticipant.student_id == student.id,
        )
        .first()
    )
    if participant is not None:
        if participant.status in {"submitted", "terminated_violation", "timed_out"}:
            raise ForbiddenError("You have already completed this assessment.")
    else:
        participant = AssessmentParticipant(
            assessment_id=assessment.id,
            student_id=student.id,
            status="joined",
            max_score=assessment.total_marks,
        )
        db.add(participant)
        db.commit()
        db.refresh(participant)

    return JoinAssessmentResponse(
        assessment_id=assessment.id,
        participant_id=participant.id,
        title=assessment.title,
        description=assessment.description,
        instructions=assessment.instructions,
        question_count=len(assessment.questions),
        total_marks=assessment.total_marks,
        duration_minutes=assessment.duration_minutes,
        sequential_navigation=assessment.sequential_navigation,
        violation_limit=assessment.violation_limit,
        violation_action=assessment.violation_action,
        status=participant.status,
    )


def start_assessment(
    db: Session, assessment_id: str, student: User, client_ip: str
) -> AssessmentParticipant:
    effective_rem, _, _ = get_effective_cooldown(db, student.firebase_uid, client_ip)
    if effective_rem > 0:
        raise CooldownActiveError(effective_rem)

    assessment, participant = _get_active_participant(db, assessment_id, student)
    if not assessment.is_published or not assessment.is_active:
        raise ForbiddenError("This assessment is no longer active.")
    if participant.status in {"submitted", "terminated_violation", "timed_out"}:
        raise ForbiddenError("You have already completed this assessment.")

    if participant.status == "joined":
        participant.status = "in_progress"
        participant.started_at = datetime.now(timezone.utc)
        participant.max_score = assessment.total_marks
        db.commit()
        db.refresh(participant)

    return participant


def get_workspace(
    db: Session, assessment_id: str, student: User
) -> WorkspaceResponse:
    assessment, participant = _get_active_participant(db, assessment_id, student)
    remaining = _compute_remaining_seconds(assessment, participant)

    if participant.status == "in_progress" and remaining <= 0:
        participant = _finalize_participant(db, assessment, participant, "timed_out")

    submissions_map = {
        s.question_id: StudentSubmissionState(
            question_id=s.question_id,
            source_code=s.source_code,
            last_stdout=s.last_stdout,
            last_stderr=s.last_stderr,
            status=s.status,
            passed_test_cases=s.passed_test_cases,
            total_test_cases=s.total_test_cases,
            score=round(float(s.score), 2),
            max_score=s.max_score,
        )
        for s in participant.submissions
    }

    return WorkspaceResponse(
        assessment_id=assessment.id,
        participant_id=participant.id,
        title=assessment.title,
        instructions=assessment.instructions,
        duration_minutes=assessment.duration_minutes,
        remaining_seconds=remaining,
        sequential_navigation=assessment.sequential_navigation,
        violation_limit=assessment.violation_limit,
        violation_action=assessment.violation_action,
        violation_count=participant.violation_count,
        status=participant.status,
        show_results_immediately=assessment.show_results_immediately,
        total_marks=assessment.total_marks,
        total_score=round(float(participant.total_score), 2),
        questions=[_serialize_question_student(q) for q in assessment.questions],
        submissions=submissions_map,
    )


def _get_or_create_submission(
    db: Session, participant: AssessmentParticipant, question: AssessmentQuestion
) -> StudentSubmission:
    sub = (
        db.query(StudentSubmission)
        .filter(
            StudentSubmission.participant_id == participant.id,
            StudentSubmission.question_id == question.id,
        )
        .first()
    )
    if sub is None:
        sub = StudentSubmission(
            participant_id=participant.id,
            question_id=question.id,
            max_score=question.points,
        )
        db.add(sub)
        db.flush()
    return sub


def save_question_answer(
    db: Session, assessment_id: str, question_id: str, student: User, source_code: str
) -> StudentSubmissionState:
    assessment, participant = _get_active_participant(db, assessment_id, student)
    _assert_in_progress(db, assessment, participant)

    question = (
        db.query(AssessmentQuestion)
        .filter(
            AssessmentQuestion.id == question_id,
            AssessmentQuestion.assessment_id == assessment.id,
        )
        .first()
    )
    if question is None:
        raise AppError("Question not found.", status_code=404)

    sub = _get_or_create_submission(db, participant, question)
    sub.source_code = source_code
    db.commit()
    db.refresh(sub)

    return StudentSubmissionState(
        question_id=sub.question_id,
        source_code=sub.source_code,
        last_stdout=sub.last_stdout,
        last_stderr=sub.last_stderr,
        status=sub.status,
        passed_test_cases=sub.passed_test_cases,
        total_test_cases=sub.total_test_cases,
        score=round(float(sub.score), 2),
        max_score=sub.max_score,
    )


async def run_question_code(
    db: Session,
    assessment_id: str,
    question_id: str,
    student: User,
    source_code: str,
    stdin: str,
) -> RunQuestionResponse:
    if not source_code.strip():
        raise BadRequestError("No code provided.")

    assessment, participant = _get_active_participant(db, assessment_id, student)
    _assert_in_progress(db, assessment, participant)

    question = (
        db.query(AssessmentQuestion)
        .filter(
            AssessmentQuestion.id == question_id,
            AssessmentQuestion.assessment_id == assessment.id,
        )
        .first()
    )
    if question is None:
        raise AppError("Question not found.", status_code=404)

    sub = _get_or_create_submission(db, participant, question)
    sub.source_code = source_code

    if getattr(question, "language", "python") == "sql":
        sql_mode = getattr(question, "sql_execution_mode", "read_only_query") or "read_only_query"
        if sql_mode == "stateful_database_task":
            res = execute_stateful_sql_script(
                student_script=source_code,
                validation_rules=None,
                max_points=question.points,
                time_limit_ms=int(getattr(question, "sql_time_limit_ms", 2000) or 2000),
            )
            sub.last_stderr = res.error
            sub.execution_time = f"{res.execution_time_ms / 1000.0:.3f}"
            db.commit()
            return _build_stateful_run_response(res)

        public_cases = [tc for tc in question.test_cases if not tc.is_hidden]
        schema_tables = _parse_json_safe(getattr(question, "sql_schema_json", "[]"), [])
        if not public_cases and not schema_tables:
            # Incomplete or unseeded SQL assessment clicked Run: execute as isolated stateful SQL
            # so SELECT results, statement messages, and tables are shown instead of "Wrong Answer".
            res = execute_stateful_sql_script(
                student_script=source_code,
                validation_rules=None,
                max_points=question.points,
                time_limit_ms=int(getattr(question, "sql_time_limit_ms", 2000) or 2000),
            )
            sub.last_stderr = res.error
            sub.execution_time = f"{res.execution_time_ms / 1000.0:.3f}"
            db.commit()
            return _build_stateful_run_response(res)

        if not public_cases:
            # Read-only SQL question with schema but no public test cases: execute against schema
            from app.services.sql_execution_service import execute_single_sql_testcase

            t_ms = int(getattr(question, "sql_time_limit_ms", 2000) or 2000)
            actual_table, err_msg, elapsed_ms = execute_single_sql_testcase(
                student_query=source_code,
                schema_tables=schema_tables,
                seed_override=None,
                time_limit_ms=t_ms,
            )
            sub.last_stderr = err_msg
            sub.execution_time = f"{elapsed_ms / 1000.0:.3f}"
            db.commit()
            return RunQuestionResponse(
                success=True,
                execution_mode="sql_stateful",
                status_description="Executed" if not err_msg else err_msg.split(":")[0],
                time=f"{elapsed_ms / 1000.0:.3f}",
                is_error=bool(err_msg),
                global_error=err_msg,
                query_results=[
                    SqlExpectedTable(columns=actual_table.columns, rows=actual_table.rows)
                ]
                if actual_table is not None
                else [],
                statement_messages=[
                    err_msg
                    if err_msg
                    else f"SELECT returned {len(actual_table.rows) if actual_table else 0} row(s)."
                ],
            )

        if not public_cases:
            # Read-only SQL question with schema but no public test cases: execute against schema
            from app.services.sql_execution_service import execute_single_sql_testcase

            t_ms = int(getattr(question, "sql_time_limit_ms", 2000) or 2000)
            actual_table, err_msg, elapsed_ms = execute_single_sql_testcase(
                student_query=source_code,
                schema_tables=schema_tables,
                seed_override=None,
                time_limit_ms=t_ms,
            )
            sub.last_stderr = err_msg
            sub.execution_time = f"{elapsed_ms / 1000.0:.3f}"
            db.commit()
            return RunQuestionResponse(
                success=True,
                execution_mode="sql_stateful",
                status_description="Executed" if not err_msg else err_msg.split(":")[0],
                time=f"{elapsed_ms / 1000.0:.3f}",
                is_error=bool(err_msg),
                global_error=err_msg,
                query_results=[
                    SqlExpectedTable(columns=actual_table.columns, rows=actual_table.rows)
                ]
                if actual_table is not None
                else [],
                statement_messages=[
                    err_msg
                    if err_msg
                    else f"SELECT returned {len(actual_table.rows) if actual_table else 0} row(s)."
                ],
            )

        summary = run_sql_test_cases(
            student_query=source_code,
            schema_tables=schema_tables,
            test_cases=public_cases,
            max_points=question.points,
            require_order=bool(getattr(question, "sql_require_order", False)),
            time_limit_ms=int(getattr(question, "sql_time_limit_ms", 2000) or 2000),
        )
        first_err = next((r.error for r in summary.results if r.error), "")
        sub.last_stderr = first_err
        sub.execution_time = f"{summary.total_time_ms / 1000.0:.3f}"
        db.commit()

        pub_results = [
            PublicCaseRunResult(
                index=r.index,
                expected_table=SqlExpectedTable(
                    columns=r.expected_table.columns, rows=r.expected_table.rows
                ),
                actual_table=SqlExpectedTable(
                    columns=r.actual_table.columns, rows=r.actual_table.rows
                )
                if r.actual_table is not None
                else None,
                execution_time_ms=r.execution_time_ms,
                passed=r.passed,
                error=r.error,
            )
            for r in summary.results
        ]
        all_passed = summary.passed_count == summary.total_count and not first_err
        return RunQuestionResponse(
            success=True,
            execution_mode="sql",
            status_description=summary.status_description,
            time=f"{summary.total_time_ms / 1000.0:.3f}",
            is_error=not all_passed,
            global_error=first_err,
            passed_count=summary.passed_count,
            total_count=summary.total_count,
            public_results=pub_results,
        )

    if question.execution_mode == "function":
        public_cases = [tc for tc in question.test_cases if not tc.is_hidden]
        if not public_cases:
            # No public test cases defined; syntax-check via Judge0 without running hidden cases
            summary = await run_function_test_cases(
                student_code=source_code,
                function_name=question.function_name,
                test_cases=[],
                max_points=question.points,
            )
            sub.last_stderr = summary.global_error
            sub.execution_time = summary.execution_time
            sub.memory_kb = summary.memory_kb
            db.commit()
            return RunQuestionResponse(
                success=True,
                execution_mode="function",
                status_description="Syntax OK (No public test cases configured)"
                if not summary.global_error
                else summary.status_description,
                time=summary.execution_time,
                memory=summary.memory_kb,
                is_error=bool(summary.global_error),
                global_error=summary.global_error,
                error_line=summary.global_error_line,
                passed_count=0,
                total_count=0,
                public_results=[],
            )

        summary = await run_function_test_cases(
            student_code=source_code,
            function_name=question.function_name,
            test_cases=public_cases,
            max_points=question.points,
        )
        sub.last_stderr = summary.global_error
        sub.execution_time = summary.execution_time
        sub.memory_kb = summary.memory_kb
        db.commit()

        pub_results = [
            PublicCaseRunResult(
                index=r.index,
                input_args=r.input_args,
                expected_output=r.expected_output,
                actual_output=r.actual_output,
                passed=r.passed,
                stdout=r.stdout,
                error=r.error,
                error_line=r.error_line,
            )
            for r in summary.results
        ]
        all_passed = summary.passed_count == summary.total_count and not summary.global_error
        return RunQuestionResponse(
            success=True,
            execution_mode="function",
            status_description="Accepted" if all_passed else "Wrong Answer / Error",
            time=summary.execution_time,
            memory=summary.memory_kb,
            is_error=not all_passed,
            global_error=summary.global_error,
            error_line=summary.global_error_line,
            passed_count=summary.passed_count,
            total_count=summary.total_count,
            public_results=pub_results,
        )

    # Optional legacy stdio mode
    result = await execute_python_via_judge0(code=source_code, stdin=stdin)
    sub.last_stdout = result.stdout
    sub.last_stderr = result.stderr or result.compile_output
    sub.execution_time = result.time
    sub.memory_kb = result.memory
    db.commit()

    return RunQuestionResponse(
        success=True,
        execution_mode="stdio",
        status_description=result.status_description,
        time=result.time,
        memory=result.memory,
        is_error=result.is_error,
        error_line=extract_error_line(result.stderr or result.compile_output),
        stdout=result.stdout,
        stderr=result.stderr,
        compile_output=result.compile_output,
    )


async def submit_question_answer(
    db: Session,
    assessment_id: str,
    question_id: str,
    student: User,
    source_code: str,
) -> SubmitQuestionResponse:
    if not source_code.strip():
        raise BadRequestError("Please write Python code before submitting.")

    assessment, participant = _get_active_participant(db, assessment_id, student)
    _assert_in_progress(db, assessment, participant)

    question = (
        db.query(AssessmentQuestion)
        .filter(
            AssessmentQuestion.id == question_id,
            AssessmentQuestion.assessment_id == assessment.id,
        )
        .first()
    )
    if question is None:
        raise AppError("Question not found.", status_code=404)

    test_cases = question.test_cases
    sub = _get_or_create_submission(db, participant, question)
    sub.source_code = source_code

    if getattr(question, "language", "python") == "sql":
        sql_mode = getattr(question, "sql_execution_mode", "read_only_query") or "read_only_query"
        if sql_mode == "stateful_database_task":
            rules = _parse_json_safe(getattr(question, "sql_validation_rules_json", "[]"), [])
            res = execute_stateful_sql_script(
                student_script=source_code,
                validation_rules=rules,
                max_points=question.points,
                time_limit_ms=int(getattr(question, "sql_time_limit_ms", 2000) or 2000),
            )
            public_val_results = [
                StatefulValidationResult(
                    label=vr.label,
                    type=vr.type,
                    passed=vr.passed,
                    points=vr.points,
                    max_points=vr.max_points,
                    details=vr.details,
                )
                for vr in res.validation_results
                if not vr.is_hidden
            ]
            sub.last_stdout = ""
            sub.last_stderr = res.error
            sub.status = "evaluated"
            sub.passed_test_cases = res.passed_count
            sub.total_test_cases = res.total_count
            sub.score = res.weighted_score
            sub.max_score = question.points
            sub.execution_time = f"{res.execution_time_ms / 1000.0:.3f}"
            sub.submitted_at = datetime.now(timezone.utc)
            db.flush()

            db.refresh(participant)
            participant.total_score = round(
                sum(float(s.score) for s in participant.submissions), 2
            )
            db.commit()

            effective_error = res.error
            if not res.error and res.total_count == 0:
                effective_error = "Teacher configuration error: no SQL validation rules are configured for this question."
            status_label = _format_submit_status_label(
                score=res.weighted_score,
                max_points=question.points,
                total_count=res.total_count,
                error_text=res.error,
                is_stateful_sql=True,
            )

            return SubmitQuestionResponse(
                success=True,
                question_id=question.id,
                execution_mode="sql_stateful",
                status=sub.status,
                passed_test_cases=res.passed_count,
                total_test_cases=res.total_count,
                hidden_passed=res.hidden_passed,
                hidden_total=res.hidden_total,
                validation_results=public_val_results,
                query_results=[
                    SqlExpectedTable(columns=t.columns, rows=t.rows) for t in res.query_results
                ],
                stateful_tables=[
                    StatefulTableSnapshot(table_name=t.table_name, columns=t.columns, rows=t.rows)
                    for t in res.final_tables
                ],
                statement_messages=res.statement_messages,
                status_label=status_label,
                global_error=effective_error,
                error_line=res.error_line,
                score=res.weighted_score,
                max_score=question.points,
                last_stderr=res.error,
                total_score=participant.total_score,
            )

        schema_tables = _parse_json_safe(getattr(question, "sql_schema_json", "[]"), [])
        summary = run_sql_test_cases(
            student_query=source_code,
            schema_tables=schema_tables,
            test_cases=test_cases,
            max_points=question.points,
            require_order=bool(getattr(question, "sql_require_order", False)),
            time_limit_ms=int(getattr(question, "sql_time_limit_ms", 2000) or 2000),
        )
        public_results: list[PublicCaseRunResult] = []
        hidden_passed = 0
        hidden_total = 0

        for r in summary.results:
            if r.is_hidden:
                hidden_total += 1
                if r.passed:
                    hidden_passed += 1
            else:
                public_results.append(
                    PublicCaseRunResult(
                        index=len(public_results),
                        expected_table=SqlExpectedTable(
                            columns=r.expected_table.columns, rows=r.expected_table.rows
                        ),
                        actual_table=SqlExpectedTable(
                            columns=r.actual_table.columns, rows=r.actual_table.rows
                        )
                        if r.actual_table is not None
                        else None,
                        execution_time_ms=r.execution_time_ms,
                        passed=r.passed,
                        error=r.error,
                    )
                )

        first_err = next((r.error for r in summary.results if r.error), "")
        sub.last_stdout = ""
        sub.last_stderr = first_err
        sub.status = "evaluated"
        sub.passed_test_cases = summary.passed_count
        sub.total_test_cases = summary.total_count
        sub.score = summary.weighted_score
        sub.max_score = question.points
        sub.execution_time = f"{summary.total_time_ms / 1000.0:.3f}"
        sub.submitted_at = datetime.now(timezone.utc)
        db.flush()

        db.refresh(participant)
        participant.total_score = round(
            sum(float(s.score) for s in participant.submissions), 2
        )
        db.commit()

        ro_status_label = _format_submit_status_label(
            score=summary.weighted_score,
            max_points=question.points,
            total_count=summary.total_count,
            error_text=first_err,
        )

        return SubmitQuestionResponse(
            success=True,
            question_id=question.id,
            execution_mode="sql",
            status=sub.status,
            passed_test_cases=summary.passed_count,
            total_test_cases=summary.total_count,
            hidden_passed=hidden_passed,
            hidden_total=hidden_total,
            public_results=public_results,
            status_label=ro_status_label,
            global_error=first_err,
            score=summary.weighted_score,
            max_score=question.points,
            last_stderr=first_err,
            total_score=participant.total_score,
        )

    if question.execution_mode == "function":
        summary = await run_function_test_cases(
            student_code=source_code,
            function_name=question.function_name,
            test_cases=test_cases,
            max_points=question.points,
        )
        public_results: list[PublicCaseRunResult] = []
        hidden_passed = 0
        hidden_total = 0

        for r in summary.results:
            if r.is_hidden:
                hidden_total += 1
                if r.passed:
                    hidden_passed += 1
            else:
                public_results.append(
                    PublicCaseRunResult(
                        index=len(public_results),
                        input_args=r.input_args,
                        expected_output=r.expected_output,
                        actual_output=r.actual_output,
                        passed=r.passed,
                        stdout=r.stdout,
                        error=r.error,
                        error_line=r.error_line,
                    )
                )

        first_err = summary.global_error or next(
            (r.error for r in summary.results if r.error), ""
        )
        sub.last_stdout = ""
        sub.last_stderr = first_err
        sub.status = "evaluated"
        sub.passed_test_cases = summary.passed_count
        sub.total_test_cases = summary.total_count
        sub.score = summary.weighted_score
        sub.max_score = question.points
        sub.execution_time = summary.execution_time
        sub.memory_kb = summary.memory_kb
        sub.submitted_at = datetime.now(timezone.utc)
        db.flush()

        db.refresh(participant)
        participant.total_score = round(
            sum(float(s.score) for s in participant.submissions), 2
        )
        db.commit()

        fn_status_label = _format_submit_status_label(
            score=summary.weighted_score,
            max_points=question.points,
            total_count=summary.total_count,
            error_text=summary.global_error or ("err" if any(r.error for r in summary.results) else ""),
        )

        return SubmitQuestionResponse(
            success=True,
            question_id=question.id,
            execution_mode="function",
            status=sub.status,
            passed_test_cases=summary.passed_count,
            total_test_cases=summary.total_count,
            hidden_passed=hidden_passed,
            hidden_total=hidden_total,
            public_results=public_results,
            status_label=fn_status_label,
            global_error=summary.global_error,
            error_line=summary.global_error_line,
            score=summary.weighted_score,
            max_score=question.points,
            last_stderr=first_err,
            total_score=participant.total_score,
        )

    # Optional legacy stdio evaluation
    passed = 0
    total = len(test_cases)
    last_stderr = ""
    last_stdout = ""
    exec_time = None
    mem_kb = None

    if total == 0:
        res = await execute_python_via_judge0(code=source_code, stdin=question.sample_input)
        last_stdout = res.stdout
        last_stderr = res.stderr or res.compile_output
        exec_time = res.time
        mem_kb = res.memory
        score = float(question.points) if not res.is_error else 0.0
    else:
        total_weight = sum(float(getattr(tc, "weight", 1.0) or 1.0) for tc in test_cases)
        passed_weight = 0.0
        for tc in test_cases:
            res = await execute_python_via_judge0(code=source_code, stdin=tc.input_data)
            exec_time = res.time or exec_time
            mem_kb = res.memory or mem_kb
            if res.stderr or res.compile_output:
                last_stderr = res.stderr or res.compile_output
            if not res.is_error and _normalize_output(res.stdout) == _normalize_output(
                tc.expected_output
            ):
                passed += 1
                passed_weight += float(getattr(tc, "weight", 1.0) or 1.0)
        score = round((passed_weight / total_weight) * question.points, 2) if total_weight > 0 else 0.0

    sub.last_stdout = last_stdout
    sub.last_stderr = last_stderr
    sub.status = "evaluated"
    sub.passed_test_cases = passed
    sub.total_test_cases = total
    sub.score = score
    sub.max_score = question.points
    sub.execution_time = exec_time
    sub.memory_kb = mem_kb
    sub.submitted_at = datetime.now(timezone.utc)
    db.flush()

    db.refresh(participant)
    participant.total_score = round(
        sum(float(s.score) for s in participant.submissions), 2
    )
    db.commit()

    stdio_status_label = _format_submit_status_label(
        score=score,
        max_points=question.points,
        total_count=total,
        error_text=last_stderr,
    )

    return SubmitQuestionResponse(
        success=True,
        question_id=question.id,
        execution_mode="stdio",
        status=sub.status,
        passed_test_cases=passed,
        total_test_cases=total,
        status_label=stdio_status_label,
        score=score,
        max_score=question.points,
        last_stderr=last_stderr,
        total_score=participant.total_score,
    )


def submit_assessment(
    db: Session, assessment_id: str, student: User
) -> SubmitAssessmentResponse:
    assessment, participant = _get_active_participant(db, assessment_id, student)
    if participant.status in {"submitted", "terminated_violation", "timed_out"}:
        raise ForbiddenError("Assessment has already been submitted.")

    remaining = _compute_remaining_seconds(assessment, participant)
    final_status = "timed_out" if remaining <= 0 else "submitted"
    participant = _finalize_participant(db, assessment, participant, final_status)

    return SubmitAssessmentResponse(
        success=True,
        status=participant.status,
        total_score=round(float(participant.total_score), 2),
        max_score=participant.max_score or assessment.total_marks,
        time_spent_seconds=participant.time_spent_seconds,
        show_results_immediately=assessment.show_results_immediately,
    )


def report_violation(
    db: Session,
    assessment_id: str,
    student: User,
    client_ip: str,
    violation_type: str,
    details: str,
) -> ViolationReportResponse:
    assessment, participant = _get_active_participant(db, assessment_id, student)
    if participant.status != "in_progress":
        return ViolationReportResponse(
            violation_count=participant.violation_count,
            violation_limit=assessment.violation_limit,
            action_taken="none",
            participant_status=participant.status,
            cooldown_seconds=0,
        )

    db.add(
        ViolationLog(
            participant_id=participant.id,
            violation_type=violation_type.strip()[:64],
            details=details.strip()[:255],
        )
    )
    participant.violation_count += 1
    db.flush()

    action_taken = "warning"
    cooldown_secs = 0

    if participant.violation_count >= assessment.violation_limit:
        participant = _finalize_participant(
            db, assessment, participant, "terminated_violation"
        )
        if assessment.violation_action == "cooldown":
            cooldown_secs = apply_session_end_cooldowns(
                db,
                student.firebase_uid,
                client_ip,
                reason=f"Assessment violation limit reached: {violation_type}",
            )
            action_taken = "cooldown"
        else:
            action_taken = "terminated"
    else:
        db.commit()

    return ViolationReportResponse(
        violation_count=participant.violation_count,
        violation_limit=assessment.violation_limit,
        action_taken=action_taken,
        participant_status=participant.status,
        cooldown_seconds=cooldown_secs,
    )


def list_student_attempts(db: Session, student: User) -> list[StudentAttemptSummary]:
    attempts = (
        db.query(AssessmentParticipant)
        .filter(AssessmentParticipant.student_id == student.id)
        .order_by(AssessmentParticipant.joined_at.desc())
        .all()
    )
    return [
        StudentAttemptSummary(
            participant_id=p.id,
            assessment_id=p.assessment_id,
            title=p.assessment.title,
            access_code=p.assessment.access_code.code if p.assessment.access_code else None,
            status=p.status,
            total_score=round(float(p.total_score), 2),
            max_score=p.max_score or p.assessment.total_marks,
            time_spent_seconds=p.time_spent_seconds,
            violation_count=p.violation_count,
            started_at=p.started_at,
            submitted_at=p.submitted_at,
            show_results_immediately=p.assessment.show_results_immediately,
        )
        for p in attempts
    ]
