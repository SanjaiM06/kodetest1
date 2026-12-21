"""Health check endpoint verifying API and PostgreSQL connectivity."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ServiceUnavailableError

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    """Check API responsiveness and PostgreSQL database connectivity."""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise ServiceUnavailableError(f"Database connectivity check failed: {exc}") from exc

    return {"status": "ok", "database": "connected"}
