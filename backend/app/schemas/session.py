"""Coding session and cooldown schemas."""

from pydantic import BaseModel, Field


class SessionStatusResponse(BaseModel):
    cooldown_remaining: int = 0
    account_cooldown_remaining: int = 0
    ip_cooldown_remaining: int = 0
    has_active_session: bool = False


class StartSessionResponse(BaseModel):
    success: bool = True
    session_id: str


class EndSessionRequest(BaseModel):
    session_id: str | None = None
    reason: str | None = Field(default=None, max_length=255)


class EndSessionResponse(BaseModel):
    success: bool = True
    cooldown_seconds: int
