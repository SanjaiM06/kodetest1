"""Authentication and user profile endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.exceptions import UnauthorizedError
from app.core.firebase import verify_firebase_token
from app.models.user import User
from app.schemas.auth import (
    SaveProfileRequest,
    TeacherRegisterRequest,
    UserProfileResponse,
    VerifyTokenRequest,
    VerifyTokenResponse,
)
from app.services.auth_service import register_teacher_from_claims, upsert_user_from_claims

router = APIRouter(prefix="/auth", tags=["auth"])


def _to_profile_response(user: User) -> UserProfileResponse:
    if user.role == "teacher" and user.teacher_profile is not None:
        name = user.teacher_profile.full_name or user.email
    elif user.student_profile is not None and user.student_profile.full_name:
        name = user.student_profile.full_name
    elif user.profile is not None and user.profile.full_name:
        name = user.profile.full_name
    else:
        name = user.email

    mobile = (
        user.student_profile.mobile
        if user.student_profile is not None and user.student_profile.mobile
        else (user.profile.mobile if user.profile is not None else "")
    )

    return UserProfileResponse(
        firebase_uid=user.firebase_uid,
        email=user.email,
        role=user.role,
        name=name,
        mobile=mobile,
        roll_number=user.student_profile.roll_number if user.student_profile else "",
        department=user.teacher_profile.department if user.teacher_profile else "",
        institution=user.teacher_profile.institution if user.teacher_profile else "",
    )


@router.post("/verify-token", response_model=VerifyTokenResponse)
def verify_token(payload: VerifyTokenRequest, db: Session = Depends(get_db)) -> VerifyTokenResponse:
    """Verify Firebase ID token and synchronize user record in PostgreSQL."""
    decoded = verify_firebase_token(payload.id_token)
    uid = decoded.get("uid")
    if not uid:
        raise UnauthorizedError("Token missing uid claim.")

    user = upsert_user_from_claims(
        db,
        firebase_uid=uid,
        email=decoded.get("email", ""),
        full_name=payload.name or decoded.get("name"),
    )
    return VerifyTokenResponse(success=True, user=_to_profile_response(user))


@router.post("/profile", response_model=VerifyTokenResponse)
def save_profile(payload: SaveProfileRequest, db: Session = Depends(get_db)) -> VerifyTokenResponse:
    """Save or update student profile (name, mobile, roll_number) after Firebase registration."""
    decoded = verify_firebase_token(payload.id_token)
    uid = decoded.get("uid")
    if not uid:
        raise UnauthorizedError("Token missing uid claim.")

    user = upsert_user_from_claims(
        db,
        firebase_uid=uid,
        email=decoded.get("email", ""),
        full_name=payload.name,
        mobile=payload.mobile,
        roll_number=payload.roll_number,
        overwrite_profile=True,
    )
    return VerifyTokenResponse(success=True, user=_to_profile_response(user))


@router.post("/teacher/register", response_model=VerifyTokenResponse)
def register_teacher(
    payload: TeacherRegisterRequest, db: Session = Depends(get_db)
) -> VerifyTokenResponse:
    """Register a teacher account after Firebase signup, enforcing invite code if configured."""
    decoded = verify_firebase_token(payload.id_token)
    uid = decoded.get("uid")
    if not uid:
        raise UnauthorizedError("Token missing uid claim.")

    user = register_teacher_from_claims(
        db,
        firebase_uid=uid,
        email=decoded.get("email", ""),
        full_name=payload.name,
        department=payload.department,
        institution=payload.institution,
        invite_code=payload.invite_code,
    )
    return VerifyTokenResponse(success=True, user=_to_profile_response(user))


@router.get("/me", response_model=UserProfileResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserProfileResponse:
    """Return the authenticated user's profile and role."""
    return _to_profile_response(current_user)
