"""Code execution request and response schemas."""

from datetime import datetime

from pydantic import BaseModel, Field


class ExecuteCodeRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=100_000)
    stdin: str = Field(default="", max_length=50_000)
    session_id: str | None = None


class ExecuteCodeResponse(BaseModel):
    success: bool = True
    execution_id: str
    stdout: str = ""
    stderr: str = ""
    compile_output: str = ""
    status_id: int | None = None
    status_description: str = "Unknown"
    time: str | None = None
    memory: int | None = None
    is_error: bool = False


class ExecutionHistoryItem(BaseModel):
    id: str
    language_id: int
    status_description: str | None = None
    execution_time: str | None = None
    memory_kb: int | None = None
    created_at: datetime

    model_config = {"from_attributes": True}
