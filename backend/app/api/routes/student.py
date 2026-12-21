"""Student-only API routes for joining, taking, running, submitting, and viewing attempts."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_student
from app.core.database import get_db
from app.models.user import User
from app.schemas.assessment import (
    JoinAssessmentRequest,
    JoinAssessmentResponse,
    RunQuestionCodeRequest,
    RunQuestionResponse,
    SaveAnswerRequest,
    StudentAttemptSummary,
    StudentSubmissionState,
    SubmitAssessmentResponse,
    SubmitQuestionRequest,
    SubmitQuestionResponse,
    ViolationReportRequest,
    ViolationReportResponse,
    WorkspaceResponse,
)
from app.services.student_assessment_service import (
    get_workspace,
    join_assessment_by_code,
    list_student_attempts,
    report_violation,
    run_question_code,
    save_question_answer,
    start_assessment,
    submit_assessment,
    submit_question_answer,
)

router = APIRouter(prefix="/student", tags=["student"])


@router.get("/assessments/attempts", response_model=list[StudentAttemptSummary])
def get_attempts(
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
) -> list[StudentAttemptSummary]:
    return list_student_attempts(db, student)


@router.post("/assessments/join", response_model=JoinAssessmentResponse)
def join_assessment(
    payload: JoinAssessmentRequest,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
) -> JoinAssessmentResponse:
    return join_assessment_by_code(db, student, payload.code)


@router.post("/assessments/{assessment_id}/start")
def start_student_assessment(
    assessment_id: str,
    client_ip: str = Depends(get_client_ip),
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
) -> dict:
    participant = start_assessment(db, assessment_id, student, client_ip)
    return {"success": True, "status": participant.status}


@router.get("/assessments/{assessment_id}/workspace", response_model=WorkspaceResponse)
def get_student_workspace(
    assessment_id: str,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
) -> WorkspaceResponse:
    return get_workspace(db, assessment_id, student)


@router.post(
    "/assessments/{assessment_id}/questions/{question_id}/save",
    response_model=StudentSubmissionState,
)
def save_answer(
    assessment_id: str,
    question_id: str,
    payload: SaveAnswerRequest,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
) -> StudentSubmissionState:
    return save_question_answer(db, assessment_id, question_id, student, payload.source_code)


@router.post(
    "/assessments/{assessment_id}/questions/{question_id}/run",
    response_model=RunQuestionResponse,
)
async def run_answer(
    assessment_id: str,
    question_id: str,
    payload: RunQuestionCodeRequest,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
) -> RunQuestionResponse:
    return await run_question_code(
        db, assessment_id, question_id, student, payload.source_code, payload.stdin
    )


@router.post(
    "/assessments/{assessment_id}/questions/{question_id}/submit",
    response_model=SubmitQuestionResponse,
)
async def submit_question(
    assessment_id: str,
    question_id: str,
    payload: SubmitQuestionRequest,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
) -> SubmitQuestionResponse:
    return await submit_question_answer(
        db, assessment_id, question_id, student, payload.source_code
    )


@router.post("/assessments/{assessment_id}/submit", response_model=SubmitAssessmentResponse)
def submit_full_assessment(
    assessment_id: str,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
) -> SubmitAssessmentResponse:
    return submit_assessment(db, assessment_id, student)


@router.post("/assessments/{assessment_id}/violation", response_model=ViolationReportResponse)
def log_violation(
    assessment_id: str,
    payload: ViolationReportRequest,
    client_ip: str = Depends(get_client_ip),
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
) -> ViolationReportResponse:
    return report_violation(
        db,
        assessment_id,
        student,
        client_ip,
        payload.violation_type,
        payload.details,
    )
