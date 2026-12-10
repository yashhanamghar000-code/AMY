"""Signed tokens: browser sessions and OAuth ``state`` values (HS256 JWT)."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt

from app.core.config import get_settings

_ALGORITHM = "HS256"


def _key() -> str:
    return get_settings().effective_secret_key


def create_session_token(user_id: str, session_version: int) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "typ": "session",
        "sub": user_id,
        "sv": session_version,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=settings.session_ttl_hours)).timestamp()),
    }
    return jwt.encode(payload, _key(), algorithm=_ALGORITHM)


def decode_session_token(token: str) -> dict[str, Any] | None:
    try:
        payload = jwt.decode(token, _key(), algorithms=[_ALGORITHM])
    except jwt.PyJWTError:
        return None
    if payload.get("typ") != "session" or not payload.get("sub"):
        return None
    return payload


def create_state_token(purpose: str, data: dict[str, Any], minutes: int = 10) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "typ": "state",
        "purpose": purpose,
        "nonce": secrets.token_urlsafe(8),
        "data": data,
        "exp": int((now + timedelta(minutes=minutes)).timestamp()),
    }
    return jwt.encode(payload, _key(), algorithm=_ALGORITHM)


def decode_state_token(token: str, purpose: str) -> dict[str, Any] | None:
    try:
        payload = jwt.decode(token, _key(), algorithms=[_ALGORITHM])
    except jwt.PyJWTError:
        return None
    if payload.get("typ") != "state" or payload.get("purpose") != purpose:
        return None
    return payload.get("data") or {}


def new_invite_token() -> tuple[str, str]:
    """Return (token for the link, SHA-256 stored in the database)."""

    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
