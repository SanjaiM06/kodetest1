"""Custom application exceptions and FastAPI exception handlers."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base application error with HTTP status code and optional payload."""

    def __init__(self, message: str, status_code: int = 400, extra: dict | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.extra = extra or {}


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Not authenticated"):
        super().__init__(message=message, status_code=401)


class ForbiddenError(AppError):
    def __init__(self, message: str = "Forbidden", extra: dict | None = None):
        super().__init__(message=message, status_code=403, extra=extra)


class CooldownActiveError(ForbiddenError):
    def __init__(self, remaining_seconds: int):
        super().__init__(
            message="Cooldown is active. Please wait before starting a new session.",
            extra={"remaining": remaining_seconds},
        )


class BadRequestError(AppError):
    def __init__(self, message: str = "Invalid request"):
        super().__init__(message=message, status_code=400)


class ServiceUnavailableError(AppError):
    def __init__(self, message: str = "External service unavailable"):
        super().__init__(message=message, status_code=503)


def register_exception_handlers(app: FastAPI) -> None:
    """Attach structured JSON exception handlers to the FastAPI app."""

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        content = {"success": False, "detail": exc.message, **exc.extra}
        return JSONResponse(status_code=exc.status_code, content=content)
