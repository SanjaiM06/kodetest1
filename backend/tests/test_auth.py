"""Authentication and user profile tests (mocked Firebase)."""

from app.core.exceptions import UnauthorizedError
from app.models.user import User


def test_protected_endpoint_requires_auth(client):
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401


def test_protected_endpoint_rejects_invalid_or_expired_token(client, monkeypatch):
    def _raise_expired(_token: str):
        raise UnauthorizedError("Firebase ID token has expired. Please sign in again.")

    monkeypatch.setattr("app.api.deps.verify_firebase_token", _raise_expired)
    resp = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer expired-token"},
    )
    assert resp.status_code == 401
    assert "expired" in resp.json()["detail"].lower()


def test_verify_token_auto_creates_user_and_profile(client, db_session):
    resp = client.post(
        "/api/auth/verify-token",
        json={"id_token": "valid-token-user-1", "name": "Alice Smith"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["user"]["firebase_uid"] == "firebase-uid-1"
    assert data["user"]["email"] == "student1@example.com"
    assert data["user"]["name"] == "Alice Smith"

    user = db_session.query(User).filter(User.firebase_uid == "firebase-uid-1").first()
    assert user is not None
    assert user.profile is not None
    assert user.profile.full_name == "Alice Smith"


def test_get_me_auto_syncs_user_in_postgres(client, db_session):
    resp = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer valid-token-user-2"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["firebase_uid"] == "firebase-uid-2"
    assert data["email"] == "student2@example.com"

    user = db_session.query(User).filter(User.firebase_uid == "firebase-uid-2").first()
    assert user is not None
    assert user.profile is not None


def test_save_profile_updates_name_and_mobile(client):
    resp = client.post(
        "/api/auth/profile",
        json={
            "id_token": "valid-token-user-1",
            "name": "Jane Doe",
            "mobile": "9876543210",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["user"]["name"] == "Jane Doe"
    assert data["user"]["mobile"] == "9876543210"

    me_resp = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer valid-token-user-1"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["name"] == "Jane Doe"
    assert me_resp.json()["mobile"] == "9876543210"
