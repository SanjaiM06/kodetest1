"""Expose the existing FastAPI app to Vercel."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.main import app

import os
from fastapi.responses import JSONResponse


@app.middleware("http")
async def require_hosted_database(request, call_next):
    if not os.getenv("DATABASE_URL") and request.url.path not in {
        "/api/docs", "/api/openapi.json", "/api/live"
    }:
        return JSONResponse(
            status_code=503,
            content={"detail": "The hosted database has not been configured yet."},
        )
    return await call_next(request)


@app.get("/api/live")
def live():
    return {"status": "online"}
