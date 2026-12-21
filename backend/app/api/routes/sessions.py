"""Coding session and cooldown endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.session import (
    EndSessionRequest,
    EndSessionResponse,
    SessionStatusResponse,
    StartSessionResponse,
)
from app.services.cooldown_service import get_effective_cooldown
from app.services.session_service import (
    deactivate_open_sessions,
    end_coding_session,
    get_active_session,
    start_coding_session,
)

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("/status", response_model=SessionStatusResponse)
def get_session_status(
    reset_active: bool = Query(default=False),
    client_ip: str = Depends(get_client_ip),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SessionStatusResponse:
    """
    Return the current account and IP cooldown status.
    When reset_active=True (e.g. fresh dashboard load), closes any stale
    active session without applying a new cooldown.
    """
    if reset_active:
        deactivate_open_sessions(db, current_user.id, reason="Dashboard reloaded")

    effective, account_rem, ip_rem = get_effective_cooldown(
        db, current_user.firebase_uid, client_ip
    )
    active = get_active_session(db, current_user.id)

    return SessionStatusResponse(
        cooldown_remaining=effective,
        account_cooldown_remaining=account_rem,
        ip_cooldown_remaining=ip_rem,
        has_active_session=active is not None,
    )


@router.post("/start", response_model=StartSessionResponse)
def start_session(
    client_ip: str = Depends(get_client_ip),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StartSessionResponse:
    """Start a new coding session if no account/IP cooldown is active."""
    session_obj = start_coding_session(db, current_user, client_ip)
    return StartSessionResponse(success=True, session_id=session_obj.id)


@router.post("/end", response_model=EndSessionResponse)
def end_session(
    payload: EndSessionRequest | None = None,
    client_ip: str = Depends(get_client_ip),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EndSessionResponse:
    """End the active coding session and enforce the 10-minute cooldown."""
    req = payload or EndSessionRequest()
    cooldown_seconds = end_coding_session(
        db,
        current_user,
        client_ip,
        session_id=req.session_id,
        reason=req.reason,
    )
    return EndSessionResponse(success=True, cooldown_seconds=cooldown_seconds)
