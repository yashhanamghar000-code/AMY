"""Sign up, sign in, sign out, current user, Google sign-in."""

from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from app.api.dependencies import current_user, limit_by_ip
from app.auth import service
from app.auth.tokens import create_session_token, create_state_token, decode_state_token
from app.core.config import get_settings
from app.core.exceptions import bad_request, forbidden
from app.db.models import User
from app.services import audit_service

router = APIRouter(prefix="/auth", tags=["Auth"])

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"


class SignupRequest(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=256)
    full_name: str = Field(default="", max_length=200)
    workspace_name: str | None = Field(default=None, max_length=200)


class LoginRequest(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=256)


class PasswordChange(BaseModel):
    current_password: str | None = Field(default=None, max_length=256)
    new_password: str = Field(max_length=256)


def set_session_cookie(response: Response, user: User) -> None:
    settings = get_settings()
    response.set_cookie(
        settings.session_cookie_name,
        create_session_token(user.id, user.session_version),
        max_age=settings.session_ttl_hours * 3600,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(settings.session_cookie_name, path="/")


async def me_payload(user: User) -> dict:
    return {"user": service.user_public(user), "workspaces": await service.list_workspaces(user.id)}


@router.get("/config")
async def auth_config():
    settings = get_settings()
    return {
        "success": True,
        "data": {
            "allow_signup": settings.allow_signup,
            "google_enabled": settings.google_login_enabled,
            "mock_mode": settings.mock_mode,
        },
    }


@router.post("/signup", dependencies=[Depends(limit_by_ip("auth", "rate_limit_auth_per_minute"))])
async def signup(payload: SignupRequest, request: Request, response: Response):
    if not get_settings().allow_signup:
        raise forbidden("Sign-up is disabled on this server.")
    user = await service.create_user(payload.email, payload.password, payload.full_name)
    if payload.workspace_name and payload.workspace_name.strip():
        await service.create_workspace(user, payload.workspace_name)
    set_session_cookie(response, user)
    await audit_service.record(
        "user.signup", user_id=user.id, ip=request.client.host if request.client else None
    )
    return {"success": True, "data": await me_payload(user)}


@router.post("/login", dependencies=[Depends(limit_by_ip("auth", "rate_limit_auth_per_minute"))])
async def login(payload: LoginRequest, request: Request, response: Response):
    user = await service.authenticate(payload.email, payload.password)
    set_session_cookie(response, user)
    await audit_service.record(
        "user.login", user_id=user.id, ip=request.client.host if request.client else None
    )
    return {"success": True, "data": await me_payload(user)}


@router.post("/logout")
async def logout(response: Response):
    clear_session_cookie(response)
    return {"success": True, "data": {"signed_out": True}}


@router.get("/me")
async def me(user: User = Depends(current_user)):
    return {"success": True, "data": await me_payload(user)}


@router.put("/password")
async def change_password(payload: PasswordChange, response: Response, user: User = Depends(current_user)):
    updated = await service.change_password(user.id, payload.current_password, payload.new_password)
    set_session_cookie(response, updated)  # keep this browser signed in
    await audit_service.record("user.password_changed", user_id=user.id)
    return {"success": True, "data": {"changed": True}}


# ----------------------------------------------------------------------
# Google sign-in (OpenID Connect, authorization code flow)
# ----------------------------------------------------------------------


@router.get("/google/start")
async def google_start():
    settings = get_settings()
    if not settings.google_login_enabled:
        raise bad_request("Google sign-in is not configured.", "GOOGLE_NOT_CONFIGURED")
    state = create_state_token("google", {})
    query = urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": settings.google_redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        }
    )
    return RedirectResponse(f"{GOOGLE_AUTH_URL}?{query}", status_code=302)


@router.get("/google/callback")
async def google_callback(code: str = "", state: str = ""):
    settings = get_settings()
    app_url = settings.public_app_url.rstrip("/")
    if not settings.google_login_enabled or decode_state_token(state, "google") is None or not code:
        return RedirectResponse(f"{app_url}/login?error=google", status_code=302)
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            token = await client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "redirect_uri": settings.google_redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            token.raise_for_status()
            info = await client.get(
                GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {token.json()['access_token']}"},
            )
            info.raise_for_status()
            profile = info.json()
    except (httpx.HTTPError, KeyError):
        return RedirectResponse(f"{app_url}/login?error=google", status_code=302)
    if not profile.get("email_verified") or not profile.get("email"):
        return RedirectResponse(f"{app_url}/login?error=google_email", status_code=302)

    user = await service.find_or_create_google_user(profile["sub"], profile["email"], profile.get("name", ""))
    response = RedirectResponse(f"{app_url}/", status_code=302)
    set_session_cookie(response, user)
    await audit_service.record("user.login_google", user_id=user.id)
    return response
