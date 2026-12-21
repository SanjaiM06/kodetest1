"""Account-level and IP-level cooldown enforcement service."""

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.cooldown import Cooldown


def _ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g. from SQLite in tests) to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_scope_cooldown_remaining(db: Session, scope_type: str, scope_key: str) -> int:
    """Return remaining cooldown seconds for a specific scope (0 if none)."""
    if not scope_key or scope_key == "unknown":
        return 0

    record = (
        db.query(Cooldown)
        .filter(Cooldown.scope_type == scope_type, Cooldown.scope_key == scope_key)
        .first()
    )
    if record is None:
        return 0

    now = datetime.now(timezone.utc)
    cooldown_until = _ensure_utc(record.cooldown_until)
    remaining = int((cooldown_until - now).total_seconds())
    return max(0, remaining)


def get_effective_cooldown(
    db: Session, firebase_uid: str, client_ip: str
) -> tuple[int, int, int]:
    """
    Return (effective_remaining, account_remaining, ip_remaining).
    Enforces whichever cooldown is longer.
    """
    account_rem = get_scope_cooldown_remaining(db, "account", firebase_uid)
    ip_rem = get_scope_cooldown_remaining(db, "ip", client_ip)
    return max(account_rem, ip_rem), account_rem, ip_rem


def set_scope_cooldown(
    db: Session,
    scope_type: str,
    scope_key: str,
    duration_seconds: int,
    reason: str | None = None,
) -> None:
    """Create or update a cooldown record for an account or IP."""
    if not scope_key or scope_key == "unknown":
        return

    until = datetime.now(timezone.utc) + timedelta(seconds=duration_seconds)
    record = (
        db.query(Cooldown)
        .filter(Cooldown.scope_type == scope_type, Cooldown.scope_key == scope_key)
        .first()
    )
    if record is None:
        record = Cooldown(
            scope_type=scope_type,
            scope_key=scope_key,
            cooldown_until=until,
            reason=reason,
        )
        db.add(record)
    else:
        record.cooldown_until = until
        record.reason = reason


def apply_session_end_cooldowns(
    db: Session,
    firebase_uid: str,
    client_ip: str,
    reason: str | None = None,
) -> int:
    """Apply both account-level and IP-level cooldowns and return duration."""
    settings = get_settings()
    duration = settings.cooldown_seconds
    set_scope_cooldown(db, "account", firebase_uid, duration, reason=reason)
    set_scope_cooldown(db, "ip", client_ip, duration, reason=reason)
    db.commit()
    return duration
