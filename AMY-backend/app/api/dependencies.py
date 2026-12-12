"""FastAPI dependencies: authentication, workspace context, permissions."""

from dataclasses import dataclass

from fastapi import Depends, Request

from app.auth import roles
from app.auth.service import get_membership, get_user, list_workspaces
from app.auth.tokens import decode_session_token
from app.core import rate_limit
from app.core.config import get_settings
from app.core.exceptions import forbidden, unauthorized
from app.core.tenancy import set_brand, set_tenant
from app.db.models import User, Workspace

WORKSPACE_HEADER = "X-AMY-Workspace"
BRAND_HEADER = "X-AMY-Brand"


def session_token_from(request_cookies, headers) -> str | None:
    settings = get_settings()
    auth = headers.get("authorization") or ""
    if auth.lower().startswith("bearer "):
        return auth[7:].strip() or None
    return request_cookies.get(settings.session_cookie_name)


async def user_from_token(token: str | None) -> User | None:
    if not token:
        return None
    payload = decode_session_token(token)
    if payload is None:
        return None
    user = await get_user(payload["sub"])
    if user is None or not user.is_active or user.session_version != payload.get("sv"):
        return None
    return user


async def current_user(request: Request) -> User:
    user = await user_from_token(session_token_from(request.cookies, request.headers))
    if user is None:
        raise unauthorized()
    request.state.user = user
    return user


async def optional_user(request: Request) -> User | None:
    return await user_from_token(session_token_from(request.cookies, request.headers))


@dataclass
class WorkspaceContext:
    user: User
    workspace: Workspace
    role: str

    @property
    def workspace_id(self) -> str:
        return self.workspace.id

    def require(self, capability: str) -> None:
        if not roles.can(self.role, capability):
            raise forbidden()


async def resolve_workspace(user: User, workspace_id: str | None) -> WorkspaceContext:
    if not workspace_id:
        workspaces = await list_workspaces(user.id)
        if not workspaces:
            raise forbidden("Create or join a workspace first.")
        workspace_id = workspaces[0]["id"]
    membership = await get_membership(workspace_id, user.id)
    if membership is None:
        # Same answer whether the workspace exists or not.
        raise forbidden("You are not a member of this workspace.")
    workspace, role = membership
    return WorkspaceContext(user=user, workspace=workspace, role=role)


async def workspace_context(
    request: Request,
    user: User = Depends(current_user),
) -> WorkspaceContext:
    workspace_id = request.headers.get(WORKSPACE_HEADER)
    if not workspace_id and request.method == "GET":
        # <img src> cannot send headers; membership is still checked below.
        workspace_id = request.query_params.get("workspace")
    ctx = await resolve_workspace(user, workspace_id)
    set_tenant(ctx.workspace_id, user.id)
    request.state.workspace_id = ctx.workspace_id
    await _bind_brand(request.headers.get(BRAND_HEADER))
    return ctx


async def _bind_brand(brand_id: str | None) -> None:
    """Agencies: the selected brand of the workspace (unknown or deleted ids are ignored)."""

    from app.repositories import get_store

    brand_id = (brand_id or "").strip()[:64]
    set_brand(brand_id if brand_id and await get_store().get_brand(brand_id) else None)


def require(capability: str):
    """Dependency factory: the current member must have ``capability``."""

    async def dependency(ctx: WorkspaceContext = Depends(workspace_context)) -> WorkspaceContext:
        ctx.require(capability)
        return ctx

    return dependency


def limit_by_ip(bucket: str, per_minute_setting: str):
    async def dependency(request: Request) -> None:
        settings = get_settings()
        await rate_limit.check(
            f"{bucket}:{rate_limit.client_ip(request)}",
            getattr(settings, per_minute_setting),
        )

    return dependency


async def limit_commands(ctx: WorkspaceContext = Depends(workspace_context)) -> None:
    await rate_limit.check(
        f"cmd:{ctx.user.id}", get_settings().rate_limit_commands_per_minute
    )
