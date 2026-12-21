"""Teacher assessment management, 8-digit code generation, leaderboard, and analytics."""

import json
import secrets
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.exceptions import AppError, BadRequestError, ForbiddenError
from app.models.assessment import (
    Assessment,
    AssessmentAccessCode,
    AssessmentParticipant,
    AssessmentQuestion,
    StudentSubmission,
    TestCase,
)
from app.models.user import User
from app.schemas.assessment import (
    AssessmentCreate,
    AssessmentDetailTeacher,
    AssessmentSummaryTeacher,
    AssessmentUpdate,
    FunctionParam,
    LeaderboardEntry,
    LeaderboardResponse,
    ParticipantSummary,
    QuestionCreate,
    QuestionResponseTeacher,
    QuestionUpdate,
    SqlColumnSchema,
    SqlExpectedTable,
    SqlTableSchema,
    SqlTableSeed,
    SqlValidationRule,
    StructuredContent,
    StudentDetailResponse,
    StudentQuestionResult,
    TeacherAnalyticsResponse,
    TestCaseResponse,
    ViolationLogItem,
)
from app.services.content_parser import parse_structured_content
from app.services.harness_service import generate_starter_code


def _display_name(user: User) -> str:
    if user.role == "teacher" and user.teacher_profile and user.teacher_profile.full_name:
        return user.teacher_profile.full_name
    if user.student_profile and user.student_profile.full_name:
        return user.student_profile.full_name
    if user.profile and user.profile.full_name:
        return user.profile.full_name
    return user.email


def get_owned_assessment(db: Session, assessment_id: str, teacher: User) -> Assessment:
    """Fetch an assessment and verify the teacher owns it."""
    assessment = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    if assessment is None:
        raise AppError("Assessment not found.", status_code=404)
    if assessment.teacher_id != teacher.id:
        raise ForbiddenError("You do not have permission to manage this assessment.")
    return assessment


def _recompute_total_marks(db: Session, assessment: Assessment) -> int:
    total = sum(q.points for q in assessment.questions)
    assessment.total_marks = total
    db.flush()
    return total


def _generate_unique_8_digit_code(db: Session) -> str:
    for _ in range(30):
        candidate = str(secrets.randbelow(90_000_000) + 10_000_000)
        exists = (
            db.query(AssessmentAccessCode)
            .filter(AssessmentAccessCode.code == candidate)
            .first()
        )
        if exists is None:
            return candidate
    raise AppError("Unable to generate a unique 8-digit assessment code.", status_code=500)


def create_assessment(db: Session, teacher: User, payload: AssessmentCreate) -> Assessment:
    assessment = Assessment(
        teacher_id=teacher.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        instructions=payload.instructions.strip(),
        duration_minutes=payload.duration_minutes,
        sequential_navigation=payload.sequential_navigation,
        violation_limit=payload.violation_limit,
        violation_action=payload.violation_action,
        show_results_immediately=payload.show_results_immediately,
        starts_at=payload.starts_at,
        ends_at=payload.ends_at,
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    return assessment


def list_teacher_assessments(db: Session, teacher: User) -> list[AssessmentSummaryTeacher]:
    assessments = (
        db.query(Assessment)
        .filter(Assessment.teacher_id == teacher.id)
        .order_by(Assessment.created_at.desc())
        .all()
    )
    return [
        AssessmentSummaryTeacher(
            id=a.id,
            title=a.title,
            description=a.description,
            duration_minutes=a.duration_minutes,
            is_published=a.is_published,
            is_active=a.is_active,
            total_marks=a.total_marks,
            question_count=len(a.questions),
            participant_count=len(a.participants),
            access_code=a.access_code.code if a.access_code else None,
            created_at=a.created_at,
        )
        for a in assessments
    ]


def parse_json_safe(raw: str | None, fallback):
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except Exception:
        return fallback


_parse_json_safe = parse_json_safe


def serialize_question_teacher(q: AssessmentQuestion) -> QuestionResponseTeacher:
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
    tcs = []
    for tc in q.test_cases:
        raw_seed = _parse_json_safe(getattr(tc, "sql_seed_json", "[]"), [])
        raw_exp = _parse_json_safe(getattr(tc, "sql_expected_json", "{}"), {})
        tcs.append(
            TestCaseResponse(
                id=tc.id,
                order_index=tc.order_index,
                input_data=tc.input_data,
                input_args=_parse_json_safe(tc.input_args_json, {}),
                expected_output=_parse_json_safe(tc.expected_output_json, tc.expected_output),
                sql_seed=[SqlTableSeed(**s) for s in raw_seed if s.get("table_name")],
                sql_expected=SqlExpectedTable(**raw_exp) if raw_exp else None,
                weight=float(getattr(tc, "weight", 1.0) or 1.0),
                is_hidden=tc.is_hidden,
            )
        )
    raw_rules = _parse_json_safe(getattr(q, "sql_validation_rules_json", "[]"), [])
    sql_rules = [SqlValidationRule(**r) for r in raw_rules if isinstance(r, dict)]
    raw_sc = _parse_json_safe(getattr(q, "structured_content_json", "{}"), {})
    if raw_sc and (raw_sc.get("overview") or raw_sc.get("tables") or raw_sc.get("parts") or raw_sc.get("instructions")):
        structured = StructuredContent(**raw_sc)
    else:
        structured = StructuredContent(**parse_structured_content(q.problem_statement, q.description, q.constraints))
    return QuestionResponseTeacher(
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
        sql_validation_rules=sql_rules,
        structured_content=structured,
        sql_require_order=bool(getattr(q, "sql_require_order", False)),
        sql_time_limit_ms=int(getattr(q, "sql_time_limit_ms", 2000) or 2000),
        points=q.points,
        test_cases=tcs,
    )


def to_teacher_detail(assessment: Assessment) -> AssessmentDetailTeacher:
    return AssessmentDetailTeacher(
        id=assessment.id,
        title=assessment.title,
        description=assessment.description,
        instructions=assessment.instructions,
        duration_minutes=assessment.duration_minutes,
        sequential_navigation=assessment.sequential_navigation,
        violation_limit=assessment.violation_limit,
        violation_action=assessment.violation_action,
        show_results_immediately=assessment.show_results_immediately,
        starts_at=assessment.starts_at,
        ends_at=assessment.ends_at,
        is_published=assessment.is_published,
        is_active=assessment.is_active,
        total_marks=assessment.total_marks,
        access_code=assessment.access_code.code if assessment.access_code else None,
        questions=[serialize_question_teacher(q) for q in assessment.questions],
        created_at=assessment.created_at,
    )


def update_assessment(
    db: Session, assessment: Assessment, payload: AssessmentUpdate
) -> Assessment:
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(assessment, field, value)
    db.commit()
    db.refresh(assessment)
    return assessment


def add_question(
    db: Session, assessment: Assessment, payload: QuestionCreate
) -> AssessmentQuestion:
    fn_name = (payload.function_name or "solve").strip()
    if payload.language == "python" and payload.execution_mode == "function" and not fn_name.isidentifier():
        raise BadRequestError(f"Function name '{fn_name}' is not a valid Python identifier.")

    params_dicts = [p.model_dump() for p in payload.function_params]
    starter = payload.starter_code
    if payload.language == "python" and payload.execution_mode == "function" and not starter.strip():
        starter = generate_starter_code(fn_name, params_dicts, payload.return_type)
    elif payload.language == "sql" and not starter.strip():
        if payload.sql_execution_mode == "stateful_database_task":
            starter = "-- Write your SQL statements below (CREATE TABLE, INSERT, SELECT, etc.)\n"
        else:
            first_tbl = payload.sql_schema[0].table_name if payload.sql_schema else "table_name"
            starter = f"-- Write your SQL query below\nSELECT *\nFROM {first_tbl};\n"

    rules_to_store = list(payload.sql_validation_rules)
    if payload.language == "sql" and payload.sql_execution_mode == "stateful_database_task" and not rules_to_store:
        from app.services.pdf_service import generate_stateful_sql_validation_rules

        rules_to_store = generate_stateful_sql_validation_rules(
            block=payload.problem_statement or payload.description,
            sql_schema=payload.sql_schema,
            structured_content=payload.structured_content,
            points=payload.points,
        )

    next_idx = len(assessment.questions)
    question = AssessmentQuestion(
        assessment_id=assessment.id,
        order_index=next_idx,
        title=payload.title.strip(),
        difficulty=payload.difficulty,
        language=payload.language,
        description=payload.description.strip(),
        problem_statement=payload.problem_statement.strip(),
        input_format=payload.input_format.strip(),
        output_format=payload.output_format.strip(),
        constraints=payload.constraints.strip(),
        sample_input=payload.sample_input,
        sample_output=payload.sample_output,
        execution_mode=payload.execution_mode,
        function_name=fn_name,
        function_params=json.dumps(params_dicts),
        return_type=payload.return_type.strip() or "Any",
        starter_code=starter,
        sql_schema_json=json.dumps([t.model_dump() for t in payload.sql_schema]),
        sql_execution_mode=payload.sql_execution_mode,
        sql_validation_rules_json=json.dumps([r.model_dump() for r in rules_to_store]),
        structured_content_json=json.dumps(payload.structured_content.model_dump()) if payload.structured_content else "{}",
        sql_require_order=payload.sql_require_order,
        sql_time_limit_ms=payload.sql_time_limit_ms,
        points=payload.points,
    )
    db.add(question)
    db.flush()

    for idx, tc in enumerate(payload.test_cases):
        exp_text = tc.expected_output if isinstance(tc.expected_output, str) else json.dumps(tc.expected_output)
        db.add(
            TestCase(
                question_id=question.id,
                order_index=idx,
                input_data=tc.input_data,
                expected_output=exp_text if exp_text is not None else "",
                input_args_json=json.dumps(tc.input_args if tc.input_args is not None else {}),
                expected_output_json=json.dumps(tc.expected_output),
                sql_seed_json=json.dumps([s.model_dump() for s in tc.sql_seed]),
                sql_expected_json=json.dumps(tc.sql_expected.model_dump()) if tc.sql_expected else "{}",
                weight=float(tc.weight or 1.0),
                is_hidden=tc.is_hidden,
            )
        )

    db.refresh(assessment)
    _recompute_total_marks(db, assessment)
    db.commit()
    db.refresh(question)
    return question


def update_question(
    db: Session, assessment: Assessment, question_id: str, payload: QuestionUpdate
) -> AssessmentQuestion:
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

    data = payload.model_dump(exclude_unset=True)
    test_cases_payload = data.pop("test_cases", None)
    params_payload = data.pop("function_params", None)
    sql_schema_payload = data.pop("sql_schema", None)
    sql_rules_payload = data.pop("sql_validation_rules", None)
    structured_payload = data.pop("structured_content", None)

    if "function_name" in data:
        fn_name = (data["function_name"] or "solve").strip()
        target_lang = data.get("language") or question.language
        if target_lang == "python" and (data.get("execution_mode") or question.execution_mode) == "function" and not fn_name.isidentifier():
            raise BadRequestError(f"Function name '{fn_name}' is not a valid Python identifier.")
        data["function_name"] = fn_name

    for field, value in data.items():
        setattr(question, field, value)

    if params_payload is not None:
        question.function_params = json.dumps(params_payload)
    if sql_schema_payload is not None:
        question.sql_schema_json = json.dumps(sql_schema_payload)
    if sql_rules_payload is not None:
        question.sql_validation_rules_json = json.dumps(sql_rules_payload)
    elif (
        question.language == "sql"
        and question.sql_execution_mode == "stateful_database_task"
        and not _parse_json_safe(question.sql_validation_rules_json, [])
    ):
        from app.services.pdf_service import generate_stateful_sql_validation_rules

        auto_rules = generate_stateful_sql_validation_rules(
            block=question.problem_statement or question.description,
            points=question.points,
        )
        if auto_rules:
            question.sql_validation_rules_json = json.dumps([r.model_dump() for r in auto_rules])
    if structured_payload is not None:
        question.structured_content_json = json.dumps(structured_payload)

    if question.language == "python" and question.execution_mode == "function" and not (question.starter_code or "").strip():
        raw_params = _parse_json_safe(question.function_params, [])
        question.starter_code = generate_starter_code(
            question.function_name, raw_params, question.return_type
        )

    if test_cases_payload is not None:
        db.query(TestCase).filter(TestCase.question_id == question.id).delete()
        for idx, tc in enumerate(test_cases_payload):
            exp_val = tc.get("expected_output")
            exp_text = exp_val if isinstance(exp_val, str) else json.dumps(exp_val)
            sql_exp = tc.get("sql_expected")
            db.add(
                TestCase(
                    question_id=question.id,
                    order_index=idx,
                    input_data=tc.get("input_data", ""),
                    expected_output=exp_text if exp_text is not None else "",
                    input_args_json=json.dumps(tc.get("input_args", {})),
                    expected_output_json=json.dumps(exp_val),
                    sql_seed_json=json.dumps(tc.get("sql_seed", [])),
                    sql_expected_json=json.dumps(sql_exp) if sql_exp else "{}",
                    weight=float(tc.get("weight", 1.0) or 1.0),
                    is_hidden=bool(tc.get("is_hidden", True)),
                )
            )

    db.flush()
    db.refresh(assessment)
    _recompute_total_marks(db, assessment)
    db.commit()
    db.refresh(question)
    return question


def delete_question(db: Session, assessment: Assessment, question_id: str) -> None:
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

    db.delete(question)
    db.flush()
    db.refresh(assessment)
    for idx, q in enumerate(assessment.questions):
        q.order_index = idx
    _recompute_total_marks(db, assessment)
    db.commit()


def reorder_questions(
    db: Session, assessment: Assessment, ordered_ids: list[str]
) -> list[AssessmentQuestion]:
    existing_map = {q.id: q for q in assessment.questions}
    if set(ordered_ids) != set(existing_map.keys()) or len(ordered_ids) != len(existing_map):
        raise BadRequestError("question_ids must match all existing questions in this assessment.")

    for idx, qid in enumerate(ordered_ids):
        existing_map[qid].order_index = idx

    db.commit()
    db.refresh(assessment)
    return assessment.questions


def publish_assessment(db: Session, assessment: Assessment) -> tuple[str, int]:
    if not assessment.questions:
        raise BadRequestError("Add at least one question before publishing.")

    total_marks = _recompute_total_marks(db, assessment)

    if assessment.access_code is None:
        code = _generate_unique_8_digit_code(db)
        db.add(
            AssessmentAccessCode(
                assessment_id=assessment.id,
                code=code,
                is_active=True,
            )
        )
    else:
        code = assessment.access_code.code
        assessment.access_code.is_active = True

    assessment.is_published = True
    assessment.is_active = True
    db.commit()
    return code, total_marks


def set_assessment_active_state(
    db: Session, assessment: Assessment, active: bool
) -> Assessment:
    assessment.is_active = active
    if assessment.access_code is not None:
        assessment.access_code.is_active = active
    db.commit()
    db.refresh(assessment)
    return assessment


def build_leaderboard_entries(assessment: Assessment) -> list[LeaderboardEntry]:
    completed_statuses = {"submitted", "timed_out", "terminated_violation"}
    completed = [p for p in assessment.participants if p.status in completed_statuses]

    # Sort: highest score first; tie-breaker: lowest time_spent_seconds, then earliest submitted_at
    completed.sort(
        key=lambda p: (
            -float(p.total_score),
            int(p.time_spent_seconds),
            p.submitted_at or datetime.max.replace(tzinfo=timezone.utc),
        )
    )

    entries: list[LeaderboardEntry] = []
    for idx, p in enumerate(completed, start=1):
        entries.append(
            LeaderboardEntry(
                rank=idx,
                student_name=_display_name(p.student),
                total_score=round(float(p.total_score), 2),
                max_score=p.max_score or assessment.total_marks,
                time_spent_seconds=p.time_spent_seconds,
                submitted_at=p.submitted_at,
            )
        )
    return entries


def get_assessment_leaderboard(
    db: Session, assessment_id: str, requester: User
) -> LeaderboardResponse:
    assessment = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    if assessment is None:
        raise AppError("Assessment not found.", status_code=404)

    if requester.role == "teacher":
        if assessment.teacher_id != requester.id:
            raise ForbiddenError("You are not authorized to view this leaderboard.")
    else:
        participant = (
            db.query(AssessmentParticipant)
            .filter(
                AssessmentParticipant.assessment_id == assessment.id,
                AssessmentParticipant.student_id == requester.id,
            )
            .first()
        )
        if participant is None:
            raise ForbiddenError("Join this assessment to view its leaderboard.")

    return LeaderboardResponse(
        assessment_id=assessment.id,
        title=assessment.title,
        total_marks=assessment.total_marks,
        entries=build_leaderboard_entries(assessment),
    )


def get_teacher_analytics(
    db: Session, assessment: Assessment
) -> TeacherAnalyticsResponse:
    completed_statuses = {"submitted", "timed_out", "terminated_violation"}
    participants_summary: list[ParticipantSummary] = []
    completed_count = 0

    for p in assessment.participants:
        if p.status in completed_statuses:
            completed_count += 1
        participants_summary.append(
            ParticipantSummary(
                participant_id=p.id,
                student_id=p.student_id,
                student_name=_display_name(p.student),
                student_email=p.student.email,
                status=p.status,
                total_score=round(float(p.total_score), 2),
                max_score=p.max_score or assessment.total_marks,
                time_spent_seconds=p.time_spent_seconds,
                violation_count=p.violation_count,
                started_at=p.started_at,
                submitted_at=p.submitted_at,
            )
        )

    registered_count = len(assessment.participants)
    return TeacherAnalyticsResponse(
        assessment_id=assessment.id,
        title=assessment.title,
        access_code=assessment.access_code.code if assessment.access_code else None,
        total_questions=len(assessment.questions),
        total_marks=assessment.total_marks,
        registered_count=registered_count,
        completed_count=completed_count,
        pending_count=max(0, registered_count - completed_count),
        is_published=assessment.is_published,
        is_active=assessment.is_active,
        leaderboard=build_leaderboard_entries(assessment),
        participants=participants_summary,
    )


def get_student_detail_for_teacher(
    db: Session, assessment: Assessment, participant_id: str
) -> StudentDetailResponse:
    participant = (
        db.query(AssessmentParticipant)
        .filter(
            AssessmentParticipant.id == participant_id,
            AssessmentParticipant.assessment_id == assessment.id,
        )
        .first()
    )
    if participant is None:
        raise AppError("Participant record not found.", status_code=404)

    sub_map: dict[str, StudentSubmission] = {
        s.question_id: s for s in participant.submissions
    }

    q_results: list[StudentQuestionResult] = []
    for q in assessment.questions:
        sub = sub_map.get(q.id)
        q_results.append(
            StudentQuestionResult(
                question_id=q.id,
                question_title=q.title,
                source_code=sub.source_code if sub else "",
                passed_test_cases=sub.passed_test_cases if sub else 0,
                total_test_cases=sub.total_test_cases if sub else len(q.test_cases),
                score=round(float(sub.score), 2) if sub else 0.0,
                max_score=q.points,
                last_stdout=sub.last_stdout if sub else "",
                last_stderr=sub.last_stderr if sub else "",
                status=sub.status if sub else "unanswered",
            )
        )

    roll_num = (
        participant.student.student_profile.roll_number
        if participant.student.student_profile
        else ""
    )

    return StudentDetailResponse(
        participant_id=participant.id,
        student_id=participant.student_id,
        student_name=_display_name(participant.student),
        student_email=participant.student.email,
        roll_number=roll_num,
        status=participant.status,
        total_score=round(float(participant.total_score), 2),
        max_score=participant.max_score or assessment.total_marks,
        started_at=participant.started_at,
        submitted_at=participant.submitted_at,
        time_spent_seconds=participant.time_spent_seconds,
        violation_count=participant.violation_count,
        questions=q_results,
        violations=[ViolationLogItem.model_validate(v) for v in participant.violations],
    )
