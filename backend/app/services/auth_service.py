"""Authentication and user profile synchronization service."""

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ForbiddenError
from app.models.user import StudentProfile, TeacherProfile, User, UserProfile


def upsert_user_from_claims(
    db: Session,
    *,
    firebase_uid: str,
    email: str,
    full_name: str | None = None,
    mobile: str | None = None,
    roll_number: str | None = None,
    overwrite_profile: bool = False,
) -> User:
    """
    Create or update a PostgreSQL user and student/shared profile from Firebase claims.
    Never elevates an existing or new user to 'teacher'.
    """
    user = db.query(User).filter(User.firebase_uid == firebase_uid).first()
    clean_email = (email or "").strip()
    clean_name = (full_name or "").strip()
    clean_mobile = (mobile or "").strip()
    clean_roll = (roll_number or "").strip()

    if user is None:
        user = User(firebase_uid=firebase_uid, email=clean_email or firebase_uid, role="student")
        db.add(user)
        db.flush()

        profile = UserProfile(
            user_id=user.id,
            full_name=clean_name or clean_email or "User",
            mobile=clean_mobile,
        )
        student_profile = StudentProfile(
            user_id=user.id,
            full_name=clean_name or clean_email or "Student",
            mobile=clean_mobile,
            roll_number=clean_roll,
        )
        db.add(profile)
        db.add(student_profile)
        db.commit()
        db.refresh(user)
        return user

    if clean_email and user.email != clean_email:
        user.email = clean_email

    if user.profile is None:
        db.add(
            UserProfile(
                user_id=user.id,
                full_name=clean_name or user.email or "User",
                mobile=clean_mobile,
            )
        )
    elif overwrite_profile:
        if clean_name:
            user.profile.full_name = clean_name
        user.profile.mobile = clean_mobile
    elif clean_name and (not user.profile.full_name or user.profile.full_name == user.email):
        user.profile.full_name = clean_name

    if user.role == "student":
        if user.student_profile is None:
            db.add(
                StudentProfile(
                    user_id=user.id,
                    full_name=clean_name or user.email or "Student",
                    mobile=clean_mobile,
                    roll_number=clean_roll,
                )
            )
        elif overwrite_profile:
            if clean_name:
                user.student_profile.full_name = clean_name
            user.student_profile.mobile = clean_mobile
            if clean_roll:
                user.student_profile.roll_number = clean_roll

    db.commit()
    db.refresh(user)
    return user


def register_teacher_from_claims(
    db: Session,
    *,
    firebase_uid: str,
    email: str,
    full_name: str,
    department: str = "",
    institution: str = "",
    invite_code: str = "",
) -> User:
    """
    Register a teacher account securely.
    - If TEACHER_INVITE_CODE is configured in .env, verifies invite_code matches.
    - Never allows an existing 'student' account to self-elevate to 'teacher'.
    """
    settings = get_settings()
    required_code = settings.teacher_invite_code.strip()
    if required_code and invite_code.strip() != required_code:
        raise ForbiddenError("Invalid teacher invite code.")

    user = db.query(User).filter(User.firebase_uid == firebase_uid).first()
    clean_email = (email or "").strip()
    clean_name = full_name.strip()

    if user is not None and user.role != "teacher":
        raise ForbiddenError(
            "This email is already registered as a Student account and cannot be elevated to Teacher."
        )

    if user is None:
        user = User(firebase_uid=firebase_uid, email=clean_email or firebase_uid, role="teacher")
        db.add(user)
        db.flush()
        db.add(UserProfile(user_id=user.id, full_name=clean_name, mobile=""))

    if user.teacher_profile is None:
        db.add(
            TeacherProfile(
                user_id=user.id,
                full_name=clean_name,
                department=department.strip(),
                institution=institution.strip(),
            )
        )
    else:
        user.teacher_profile.full_name = clean_name
        user.teacher_profile.department = department.strip()
        user.teacher_profile.institution = institution.strip()

    if user.profile is not None:
        user.profile.full_name = clean_name

    db.commit()
    db.refresh(user)
    return user
