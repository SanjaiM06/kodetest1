"""FastAPI dependencies for authentication, role checks, and request metadata."""

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.firebase import verify_firebase_token
from app.models.user import User
from app.services.auth_service import upsert_user_from_claims


def get_client_ip(request: Request) -> str:
    """Extract client IP, respecting X-Forwarded-For behind reverse proxies."""
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    """
    Verify Firebase Bearer ID token and return the corresponding PostgreSQL User.
    Automatically creates or updates the user record if needed (always as 'student' for new users).
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise UnauthorizedError("Missing or invalid Authorization header.")

    token = authorization.split(" ", 1)[1].strip()
    decoded = verify_firebase_token(token)

    uid = decoded.get("uid")
    if not uid:
        raise UnauthorizedError("Token missing uid claim.")

    return upsert_user_from_claims(
        db,
        firebase_uid=uid,
        email=decoded.get("email", ""),
        full_name=decoded.get("name"),
    )


def require_teacher(current_user: User = Depends(get_current_user)) -> User:
    """Ensure the authenticated user has the 'teacher' role."""
    if current_user.role != "teacher":
        raise ForbiddenError("Teacher access required.")
    return current_user


def require_student(current_user: User = Depends(get_current_user)) -> User:
    """Ensure the authenticated user has the 'student' role."""
    if current_user.role != "student":
        raise ForbiddenError("Student access required.")
    return current_user
