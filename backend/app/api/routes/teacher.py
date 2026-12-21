"""Teacher-only API routes for assessments, questions, PDF extraction, and analytics."""

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import require_teacher
from app.core.database import get_db
from app.core.exceptions import BadRequestError
from app.models.user import User
from app.schemas.assessment import (
    AssessmentCreate,
    AssessmentDetailTeacher,
    AssessmentSummaryTeacher,
    AssessmentUpdate,
    PdfExtractResponse,
    PublishAssessmentResponse,
    QuestionCreate,
    QuestionReorderRequest,
    QuestionResponseTeacher,
    QuestionUpdate,
    StudentDetailResponse,
    TeacherAnalyticsResponse,
)
from app.services.assessment_service import (
    add_question,
    create_assessment,
    delete_question,
    get_owned_assessment,
    get_student_detail_for_teacher,
    get_teacher_analytics,
    list_teacher_assessments,
    publish_assessment,
    reorder_questions,
    serialize_question_teacher,
    set_assessment_active_state,
    to_teacher_detail,
    update_assessment,
    update_question,
)
from app.services.pdf_service import extract_questions_from_pdf

router = APIRouter(prefix="/teacher", tags=["teacher"])


@router.get("/assessments", response_model=list[AssessmentSummaryTeacher])
def list_assessments(
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> list[AssessmentSummaryTeacher]:
    return list_teacher_assessments(db, teacher)


@router.post("/assessments", response_model=AssessmentDetailTeacher)
def create_new_assessment(
    payload: AssessmentCreate,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> AssessmentDetailTeacher:
    assessment = create_assessment(db, teacher, payload)
    return to_teacher_detail(assessment)


@router.get("/assessments/{assessment_id}", response_model=AssessmentDetailTeacher)
def get_assessment_detail(
    assessment_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> AssessmentDetailTeacher:
    assessment = get_owned_assessment(db, assessment_id, teacher)
    return to_teacher_detail(assessment)


@router.patch("/assessments/{assessment_id}", response_model=AssessmentDetailTeacher)
def patch_assessment(
    assessment_id: str,
    payload: AssessmentUpdate,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> AssessmentDetailTeacher:
    assessment = get_owned_assessment(db, assessment_id, teacher)
    updated = update_assessment(db, assessment, payload)
    return to_teacher_detail(updated)


@router.post("/assessments/{assessment_id}/questions", response_model=QuestionResponseTeacher)
def create_question(
    assessment_id: str,
    payload: QuestionCreate,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> QuestionResponseTeacher:
    assessment = get_owned_assessment(db, assessment_id, teacher)
    question = add_question(db, assessment, payload)
    return serialize_question_teacher(question)


@router.patch(
    "/assessments/{assessment_id}/questions/{question_id}",
    response_model=QuestionResponseTeacher,
)
def patch_question(
    assessment_id: str,
    question_id: str,
    payload: QuestionUpdate,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> QuestionResponseTeacher:
    assessment = get_owned_assessment(db, assessment_id, teacher)
    question = update_question(db, assessment, question_id, payload)
    return serialize_question_teacher(question)


@router.delete("/assessments/{assessment_id}/questions/{question_id}")
def remove_question(
    assessment_id: str,
    question_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> dict:
    assessment = get_owned_assessment(db, assessment_id, teacher)
    delete_question(db, assessment, question_id)
    return {"success": True}


@router.post(
    "/assessments/{assessment_id}/questions/reorder",
    response_model=list[QuestionResponseTeacher],
)
def reorder_assessment_questions(
    assessment_id: str,
    payload: QuestionReorderRequest,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> list[QuestionResponseTeacher]:
    assessment = get_owned_assessment(db, assessment_id, teacher)
    questions = reorder_questions(db, assessment, payload.question_ids)
    return [serialize_question_teacher(q) for q in questions]


@router.post("/pdf/extract", response_model=PdfExtractResponse)
async def extract_pdf_questions(
    file: UploadFile = File(...),
    _teacher: User = Depends(require_teacher),
) -> PdfExtractResponse:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise BadRequestError("Please upload a valid .pdf file.")
    pdf_bytes = await file.read()
    page_count, drafts, warnings = extract_questions_from_pdf(pdf_bytes)
    return PdfExtractResponse(
        success=True,
        page_count=page_count,
        extracted_questions=drafts,
        warnings=warnings,
    )


@router.post("/assessments/{assessment_id}/publish", response_model=PublishAssessmentResponse)
def publish_teacher_assessment(
    assessment_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> PublishAssessmentResponse:
    assessment = get_owned_assessment(db, assessment_id, teacher)
    code, total_marks = publish_assessment(db, assessment)
    return PublishAssessmentResponse(
        success=True,
        assessment_id=assessment.id,
        access_code=code,
        total_marks=total_marks,
    )


@router.post("/assessments/{assessment_id}/close", response_model=AssessmentDetailTeacher)
def close_teacher_assessment(
    assessment_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> AssessmentDetailTeacher:
    assessment = get_owned_assessment(db, assessment_id, teacher)
    updated = set_assessment_active_state(db, assessment, False)
    return to_teacher_detail(updated)


@router.post("/assessments/{assessment_id}/reopen", response_model=AssessmentDetailTeacher)
def reopen_teacher_assessment(
    assessment_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> AssessmentDetailTeacher:
    assessment = get_owned_assessment(db, assessment_id, teacher)
    updated = set_assessment_active_state(db, assessment, True)
    return to_teacher_detail(updated)


@router.get("/assessments/{assessment_id}/analytics", response_model=TeacherAnalyticsResponse)
def get_analytics(
    assessment_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> TeacherAnalyticsResponse:
    assessment = get_owned_assessment(db, assessment_id, teacher)
    return get_teacher_analytics(db, assessment)


@router.get(
    "/assessments/{assessment_id}/students/{participant_id}",
    response_model=StudentDetailResponse,
)
def get_student_detail(
    assessment_id: str,
    participant_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> StudentDetailResponse:
    assessment = get_owned_assessment(db, assessment_id, teacher)
    return get_student_detail_for_teacher(db, assessment, participant_id)
