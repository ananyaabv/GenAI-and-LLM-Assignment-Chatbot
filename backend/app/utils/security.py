"""JWT session verification and authorization helpers."""

from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Header

from app.config import get_settings


@dataclass(frozen=True)
class AuthenticatedPatient:
    patient_id: str
    display_name: str
    token_id: Optional[str] = None
    verified_via: str = "jwt"


def create_patient_session_token(
    patient_id: str,
    display_name: str,
    token_id: Optional[str] = None,
) -> tuple[str, int]:
    """Create a signed JWT session token for a verified patient."""
    settings = get_settings()
    expires_minutes = settings.jwt_expire_minutes
    now = datetime.now(timezone.utc)
    payload = {
        "sub": patient_id,
        "name": display_name,
        "token_id": token_id,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
        "scope": "patient_queue_read",
    }
    encoded = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return encoded, expires_minutes


def decode_patient_session_token(bearer_token: str) -> Optional[AuthenticatedPatient]:
    """Verify and decode a patient JWT. Returns None when invalid or expired."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            bearer_token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp"]},
        )
        if payload.get("scope") != "patient_queue_read":
            return None
        return AuthenticatedPatient(
            patient_id=str(payload["sub"]),
            display_name=str(payload.get("name", "Patient")),
            token_id=payload.get("token_id"),
            verified_via="jwt",
        )
    except jwt.PyJWTError:
        return None


def extract_optional_patient(authorization: Optional[str] = Header(default=None)) -> Optional[AuthenticatedPatient]:
    """FastAPI dependency: extracts authenticated patient if Authorization Bearer header is present."""
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return decode_patient_session_token(parts[1].strip())


def constant_time_equals(a: str, b: str) -> bool:
    """Compare two secrets safely in constant time."""
    if not a or not b:
        return False
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))
