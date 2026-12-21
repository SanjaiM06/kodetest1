"""Firebase Admin SDK initialization and ID token verification."""

import base64
import json
import os
import ssl
import sys
import tempfile
from typing import Any

import firebase_admin
from firebase_admin import auth as firebase_auth
from firebase_admin import credentials

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError, UnauthorizedError


def _bridge_windows_certificates() -> None:
    """Bridge Windows root certificates to gRPC/requests to prevent SSL errors."""
    if sys.platform != "win32":
        return
    try:
        certs = []
        for store_name in ("ROOT", "CA", "MY"):
            for cert, _encoding, _trust in ssl.enum_certificates(store_name):
                b64_str = base64.b64encode(cert).decode("ascii")
                lines = [b64_str[i : i + 64] for i in range(0, len(b64_str), 64)]
                pem = (
                    "-----BEGIN CERTIFICATE-----\n"
                    + "\n".join(lines)
                    + "\n-----END CERTIFICATE-----\n"
                )
                certs.append(pem)

        bundle_path = os.path.join(tempfile.gettempdir(), "win_ca_bundle.pem")
        with open(bundle_path, "w", encoding="utf-8") as f:
            f.writelines(certs)

        os.environ.setdefault("GRPC_DEFAULT_SSL_ROOTS_FILE_PATH", bundle_path)
        os.environ.setdefault("REQUESTS_CA_BUNDLE", bundle_path)
        os.environ.setdefault("SSL_CERT_FILE", bundle_path)
    except Exception:
        # Non-fatal on environments where certificate enumeration is restricted
        pass


def _ensure_firebase_initialized() -> None:
    """Initialize Firebase Admin SDK once when credentials are available."""
    if firebase_admin._apps:
        return

    _bridge_windows_certificates()
    settings = get_settings()

    cred = None
    candidate_paths = [
        settings.firebase_service_account_path,
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), settings.firebase_service_account_path),
    ]

    for path in candidate_paths:
        if path and os.path.isfile(path):
            cred = credentials.Certificate(path)
            break

    if cred is None and settings.firebase_service_account:
        try:
            service_account_info = json.loads(settings.firebase_service_account)
            cred = credentials.Certificate(service_account_info)
        except json.JSONDecodeError as exc:
            raise ServiceUnavailableError(
                "FIREBASE_SERVICE_ACCOUNT contains invalid JSON."
            ) from exc

    if cred is None:
        raise ServiceUnavailableError(
            "Firebase Admin credentials are not configured. "
            "Provide serviceAccountKey.json or set FIREBASE_SERVICE_ACCOUNT."
        )

    firebase_admin.initialize_app(cred)


def verify_firebase_token(id_token: str) -> dict[str, Any]:
    """Verify a Firebase ID token and return its decoded claims."""
    if not id_token or not id_token.strip():
        raise UnauthorizedError("Missing Firebase ID token.")

    _ensure_firebase_initialized()

    try:
        return firebase_auth.verify_id_token(id_token, clock_skew_seconds=10)
    except firebase_auth.ExpiredIdTokenError as exc:
        raise UnauthorizedError("Firebase ID token has expired. Please sign in again.") from exc
    except firebase_auth.RevokedIdTokenError as exc:
        raise UnauthorizedError("Firebase ID token has been revoked. Please sign in again.") from exc
    except firebase_auth.InvalidIdTokenError as exc:
        raise UnauthorizedError(f"Invalid Firebase ID token: {exc}") from exc
    except Exception as exc:
        raise UnauthorizedError(f"Invalid or expired Firebase token: {exc}") from exc
