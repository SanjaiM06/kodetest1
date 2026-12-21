"""Pytest fixtures for CodeTest backend tests (mocked Firebase & Judge0, isolated SQLite DB)."""

import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Ensure settings load without requiring external secrets during tests
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["COOLDOWN_SECONDS"] = "600"
os.environ["TEACHER_INVITE_CODE"] = ""

from app.core.config import get_settings  # noqa: E402
get_settings.cache_clear()

from app.core.database import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
import app.models  # noqa: F401, E402


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def fake_firebase(monkeypatch: pytest.MonkeyPatch):
    """Mock Firebase ID token verification for deterministic backend tests."""
    tokens = {
        "valid-token-user-1": {
            "uid": "firebase-uid-1",
            "email": "student1@example.com",
            "name": "Student One",
        },
        "valid-token-user-2": {
            "uid": "firebase-uid-2",
            "email": "student2@example.com",
            "name": "Student Two",
        },
        "valid-token-teacher-1": {
            "uid": "firebase-teacher-1",
            "email": "teacher1@university.edu",
            "name": "Prof. Ada Lovelace",
        },
        "valid-token-teacher-2": {
            "uid": "firebase-teacher-2",
            "email": "teacher2@university.edu",
            "name": "Prof. Alan Turing",
        },
    }

    def _mock_verify(id_token: str) -> dict:
        if id_token in tokens:
            return tokens[id_token]
        from app.core.exceptions import UnauthorizedError

        raise UnauthorizedError("Invalid or expired Firebase token")

    monkeypatch.setattr("app.api.deps.verify_firebase_token", _mock_verify)
    monkeypatch.setattr("app.api.routes.auth.verify_firebase_token", _mock_verify)
    return tokens


@pytest.fixture()
def client(db_session: Session, fake_firebase) -> Generator[TestClient, None, None]:
    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
