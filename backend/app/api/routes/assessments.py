"""Shared authorized assessment routes (leaderboard)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.assessment import LeaderboardResponse
from app.services.assessment_service import get_assessment_leaderboard

router = APIRouter(prefix="/assessments", tags=["assessments"])


@router.get("/{assessment_id}/leaderboard", response_model=LeaderboardResponse)
def read_leaderboard(
    assessment_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LeaderboardResponse:
    return get_assessment_leaderboard(db, assessment_id, current_user)
