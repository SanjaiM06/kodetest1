"""Authentication and user profile schemas."""

from pydantic import BaseModel, Field


class VerifyTokenRequest(BaseModel):
    """Payload sent after Firebase email/password or Google login."""

    id_token: str = Field(..., min_length=1)
    name: str | None = Field(default=None, max_length=255)


class SaveProfileRequest(BaseModel):
    """Payload sent after Firebase student signup to store profile metadata."""

    id_token: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1, max_length=255)
    mobile: str = Field(default="", max_length=32)
    roll_number: str = Field(default="", max_length=64)


class TeacherRegisterRequest(BaseModel):
    """Payload sent after Firebase teacher signup."""

    id_token: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1, max_length=255)
    department: str = Field(default="", max_length=128)
    institution: str = Field(default="", max_length=255)
    invite_code: str = Field(default="", max_length=128)


class UserProfileResponse(BaseModel):
    """Public user and profile representation including role."""

    firebase_uid: str
    email: str
    role: str = "student"
    name: str
    mobile: str = ""
    roll_number: str = ""
    department: str = ""
    institution: str = ""


class VerifyTokenResponse(BaseModel):
    success: bool = True
    user: UserProfileResponse
