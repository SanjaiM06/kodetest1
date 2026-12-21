"""Coding session lifecycle service."""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.exceptions import CooldownActiveError
from app.models.session import CodingSession
from app.models.user import User
from app.services.cooldown_service import (
    apply_session_end_cooldowns,
    get_effective_cooldown,
)


def deactivate_open_sessions(db: Session, user_id: int, reason: str | None = None) -> None:
    """Close any currently active sessions for the user without triggering cooldown."""
    open_sessions = (
        db.query(CodingSession)
        .filter(CodingSession.user_id == user_id, CodingSession.is_active.is_(True))
        .all()
    )
    now = datetime.now(timezone.utc)
    for sess in open_sessions:
        sess.is_active = False
        sess.ended_at = now
        if reason and not sess.violation_reason:
            sess.violation_reason = reason
    if open_sessions:
        db.commit()


def get_active_session(db: Session, user_id: int) -> CodingSession | None:
    """Return the user's currently active CodingSession, if any."""
    return (
        db.query(CodingSession)
        .filter(CodingSession.user_id == user_id, CodingSession.is_active.is_(True))
        .order_by(CodingSession.started_at.desc())
        .first()
    )


def start_coding_session(db: Session, user: User, client_ip: str) -> CodingSession:
    """Start a new coding session if neither account nor IP is in cooldown."""
    effective_rem, _, _ = get_effective_cooldown(db, user.firebase_uid, client_ip)
    if effective_rem > 0:
        raise CooldownActiveError(effective_rem)

    deactivate_open_sessions(db, user.id, reason="Superseded by new session")

    new_session = CodingSession(
        user_id=user.id,
        client_ip=client_ip,
        is_active=True,
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)
    return new_session


def end_coding_session(
    db: Session,
    user: User,
    client_ip: str,
    session_id: str | None = None,
    reason: str | None = None,
) -> int:
    """End active session(s) and enforce account + IP cooldowns."""
    now = datetime.now(timezone.utc)
    query = db.query(CodingSession).filter(
        CodingSession.user_id == user.id,
        CodingSession.is_active.is_(True),
    )
    if session_id:
        specific = (
            db.query(CodingSession)
            .filter(CodingSession.id == session_id, CodingSession.user_id == user.id)
            .first()
        )
        if specific and specific.is_active:
            specific.is_active = False
            specific.ended_at = now
            specific.violation_reason = reason

    for sess in query.all():
        sess.is_active = False
        sess.ended_at = now
        if reason:
            sess.violation_reason = reason

    db.commit()
    return apply_session_end_cooldowns(db, user.firebase_uid, client_ip, reason=reason)
