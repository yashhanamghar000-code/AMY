"""Per-workspace LinkedIn connection and publishing."""

from uuid import uuid4

from fastapi import APIRouter, Depends
from fastapi.responses import RedirectResponse

from app.api.dependencies import WorkspaceContext, require
from app.auth import roles
from app.auth.service import get_membership
from app.auth.tokens import create_state_token, decode_state_token
from app.core.config import get_settings
from app.core.exceptions import bad_request
from app.core.tenancy import tenant
from app.integrations.linkedin import connections
from app.services import audit_service
from app.services.publishing_service import publish_post

router = APIRouter(prefix="/linkedin", tags=["LinkedIn"])


@router.get("/status")
async def linkedin_status(ctx: WorkspaceContext = Depends(require("read"))):
    data = connections.public_connection(await connections.get_connection())
    data["mock_mode"] = get_settings().mock_mode
    data["oauth_configured"] = connections.oauth_configured()
    return {"success": True, "data": data}


@router.post("/connect")
async def connect(ctx: WorkspaceContext = Depends(require("manage_linkedin"))):
    """
    Mock mode: creates a demo connection immediately.
    Otherwise: returns the LinkedIn authorization URL to open.
    """

    if get_settings().mock_mode:
        profile_name = ctx.workspace.name
        await connections.save_connection(
            account_id=f"mock-{uuid4().hex[:10]}",
            display_name=f"{profile_name} (demo)",
            author_urn=f"urn:li:organization:mock-{ctx.workspace_id[:8]}",
            account_type="organization",
            provider="mock",
            access_token=None,
            refresh_token=None,
            expires_in=None,
            connected_by=ctx.user.id,
        )
        await audit_service.record("linkedin.connected", details={"mode": "mock"})
        return {
            "success": True,
            "data": {"mode": "mock", **connections.public_connection(await connections.get_connection())},
        }

    state = create_state_token("linkedin", {"w": ctx.workspace_id, "u": ctx.user.id})
    return {"success": True, "data": {"mode": "oauth", "authorize_url": connections.authorize_url(state)}}


@router.get("/oauth/callback")
async def oauth_callback(code: str = "", state: str = "", error: str = ""):
    app_url = get_settings().public_app_url.rstrip("/")
    data = decode_state_token(state, "linkedin")
    if error or not code or data is None:
        return RedirectResponse(f"{app_url}/settings/linkedin?linkedin=error", status_code=302)

    membership = await get_membership(data["w"], data["u"])
    if membership is None or not roles.can(membership[1], "manage_linkedin"):
        return RedirectResponse(f"{app_url}/settings/linkedin?linkedin=forbidden", status_code=302)

    try:
        account = await connections.exchange_code(code)
    except Exception:
        return RedirectResponse(f"{app_url}/settings/linkedin?linkedin=error", status_code=302)

    with tenant(data["w"], data["u"]):
        await connections.save_connection(
            account_id=account["account_id"],
            display_name=account["display_name"],
            author_urn=account["author_urn"],
            account_type="person",
            provider="linkedin",
            access_token=account["access_token"],
            refresh_token=account.get("refresh_token"),
            expires_in=account.get("expires_in"),
            connected_by=data["u"],
        )
        await audit_service.record("linkedin.connected", details={"mode": "oauth"})
    return RedirectResponse(f"{app_url}/settings/linkedin?linkedin=connected", status_code=302)


@router.delete("/connection")
async def disconnect(ctx: WorkspaceContext = Depends(require("manage_linkedin"))):
    removed = await connections.delete_connection()
    if removed:
        await audit_service.record("linkedin.disconnected")
    return {"success": True, "data": {"connected": False}}


@router.post("/publish/{post_id}")
async def publish(post_id: str, ctx: WorkspaceContext = Depends(require("publish_posts"))):
    try:
        result = await publish_post(post_id)
    except (ValueError, RuntimeError) as exc:
        raise bad_request(str(exc), "PUBLISH_FAILED")
    await audit_service.record("post.published", target=post_id)
    return {"success": True, "data": result}
