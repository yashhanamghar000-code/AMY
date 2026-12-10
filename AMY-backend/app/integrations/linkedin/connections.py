"""
Per-workspace LinkedIn connection (OAuth tokens are stored encrypted).
"""

from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlencode

import httpx

from app.auth.crypto import decrypt, encrypt
from app.core.config import get_settings
from app.core.exceptions import bad_request
from app.core.tenancy import current_workspace_id
from app.db.models import LinkedInConnection
from app.db.session import session_scope

AUTHORIZE_URL = "https://www.linkedin.com/oauth/v2/authorization"
TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
USERINFO_URL = "https://api.linkedin.com/v2/userinfo"


def public_connection(row: LinkedInConnection | None) -> dict[str, Any]:
    if row is None:
        return {"connected": False}
    return {
        "connected": True,
        "provider": row.provider,
        "account_id": row.account_id,
        "display_name": row.display_name,
        "account_type": row.account_type,
        "connected_at": row.connected_at.isoformat() if row.connected_at else None,
        "expires_at": row.expires_at.isoformat() if row.expires_at else None,
    }


async def get_connection(workspace_id: str | None = None) -> LinkedInConnection | None:
    async with session_scope() as session:
        return await session.get(LinkedInConnection, workspace_id or current_workspace_id())


async def save_connection(
    *,
    account_id: str,
    display_name: str,
    author_urn: str,
    account_type: str,
    provider: str,
    access_token: str | None,
    refresh_token: str | None,
    expires_in: int | None,
    connected_by: str | None,
) -> LinkedInConnection:
    workspace_id = current_workspace_id()
    expires_at = (
        datetime.now(timezone.utc) + timedelta(seconds=expires_in) if expires_in else None
    )
    async with session_scope() as session:
        row = await session.get(LinkedInConnection, workspace_id)
        if row is None:
            row = LinkedInConnection(workspace_id=workspace_id)
            session.add(row)
        row.account_id = account_id
        row.display_name = display_name
        row.author_urn = author_urn
        row.account_type = account_type
        row.provider = provider
        row.access_token_enc = encrypt(access_token)
        row.refresh_token_enc = encrypt(refresh_token)
        row.expires_at = expires_at
        row.connected_by = connected_by
        row.connected_at = datetime.now(timezone.utc)
    return row


async def delete_connection() -> bool:
    async with session_scope() as session:
        row = await session.get(LinkedInConnection, current_workspace_id())
        if row is None:
            return False
        await session.delete(row)
    return True


def access_token_of(row: LinkedInConnection) -> str | None:
    return decrypt(row.access_token_enc)


# ----------------------------------------------------------------------
# OAuth (real LinkedIn)
# ----------------------------------------------------------------------


def oauth_configured() -> bool:
    settings = get_settings()
    return bool(settings.linkedin_client_id and settings.linkedin_client_secret)


def authorize_url(state: str) -> str:
    settings = get_settings()
    if not oauth_configured():
        raise bad_request(
            "LinkedIn is not configured on this server (LINKEDIN_CLIENT_ID / "
            "LINKEDIN_CLIENT_SECRET).",
            "LINKEDIN_NOT_CONFIGURED",
        )
    query = urlencode(
        {
            "response_type": "code",
            "client_id": settings.linkedin_client_id,
            "redirect_uri": settings.linkedin_redirect_uri,
            "state": state,
            "scope": settings.linkedin_scopes,
        }
    )
    return f"{AUTHORIZE_URL}?{query}"


async def exchange_code(code: str) -> dict[str, Any]:
    settings = get_settings()
    async with httpx.AsyncClient(timeout=30) as client:
        token_response = await client.post(
            TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": settings.linkedin_redirect_uri,
                "client_id": settings.linkedin_client_id,
                "client_secret": settings.linkedin_client_secret,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        token_response.raise_for_status()
        token = token_response.json()
        profile_response = await client.get(
            USERINFO_URL, headers={"Authorization": f"Bearer {token['access_token']}"}
        )
        profile_response.raise_for_status()
        profile = profile_response.json()
    return {
        "access_token": token["access_token"],
        "refresh_token": token.get("refresh_token"),
        "expires_in": token.get("expires_in"),
        "account_id": profile["sub"],
        "display_name": profile.get("name") or "LinkedIn member",
        "author_urn": f"urn:li:person:{profile['sub']}",
    }
