"""Code execution endpoints powered by Judge0."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import BadRequestError, ForbiddenError
from app.models.execution import ExecutionHistory
from app.models.user import User
from app.schemas.execution import (
    ExecuteCodeRequest,
    ExecuteCodeResponse,
    ExecutionHistoryItem,
)
from app.services.judge0_service import execute_python_via_judge0
from app.services.session_service import get_active_session

router = APIRouter(prefix="/execute", tags=["execute"])


@router.post("", response_model=ExecuteCodeResponse)
async def execute_code(
    payload: ExecuteCodeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExecuteCodeResponse:
    """Execute Python code via Judge0 for an active coding session."""
    if not payload.code.strip():
        raise BadRequestError("No code provided.")

    active_session = get_active_session(db, current_user.id)
    if active_session is None:
        raise ForbiddenError("Start a session first.")

    if payload.session_id and active_session.id != payload.session_id:
        raise ForbiddenError("Session is not active or does not match.")

    settings = get_settings()
    result = await execute_python_via_judge0(code=payload.code, stdin=payload.stdin)

    history = ExecutionHistory(
        user_id=current_user.id,
        session_id=active_session.id,
        language_id=settings.judge0_python_language_id,
        source_code=payload.code,
        stdin=payload.stdin,
        stdout=result.stdout,
        stderr=result.stderr,
        compile_output=result.compile_output,
        status_id=result.status_id,
        status_description=result.status_description,
        execution_time=result.time,
        memory_kb=result.memory,
        judge0_token=result.token,
    )
    db.add(history)
    db.commit()
    db.refresh(history)

    return ExecuteCodeResponse(
        success=True,
        execution_id=history.id,
        stdout=result.stdout,
        stderr=result.stderr,
        compile_output=result.compile_output,
        status_id=result.status_id,
        status_description=result.status_description,
        time=result.time,
        memory=result.memory,
        is_error=result.is_error,
    )


@router.get("/history", response_model=list[ExecutionHistoryItem])
def get_execution_history(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ExecutionHistoryItem]:
    """Return recent code executions for the authenticated user."""
    records = (
        db.query(ExecutionHistory)
        .filter(ExecutionHistory.user_id == current_user.id)
        .order_by(ExecutionHistory.created_at.desc())
        .limit(limit)
        .all()
    )
    return [ExecutionHistoryItem.model_validate(item) for item in records]
