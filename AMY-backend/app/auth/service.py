"""Account, workspace and membership operations."""

import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.auth import roles
from app.auth.passwords import (
    DUMMY_HASH,
    hash_password,
    validate_password,
    verify_password,
)
from app.auth.tokens import hash_token, new_invite_token
from app.billing.plans import get_plan
from app.core.exceptions import (
    UsageLimitError,
    bad_request,
    conflict,
    forbidden,
    not_found,
    unauthorized,
)
from app.db.models import CompanyProfile, Invitation, Membership, User, Workspace
from app.db.session import session_scope
from app.repositories.company_profile import EMPTY_PROFILE

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
INVITE_TTL_DAYS = 7


def normalize_email(email: str) -> str:
    value = (email or "").strip().lower()
    if not EMAIL_RE.match(value) or len(value) > 320:
        raise bad_request("Enter a valid e-mail address.", "INVALID_EMAIL")
    return value


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60] or "workspace"
    return f"{slug}-{secrets.token_hex(3)}"


def user_public(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "has_password": bool(user.password_hash),
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


def workspace_public(workspace: Workspace, role: str) -> dict[str, Any]:
    return {
        "id": workspace.id,
        "name": workspace.name,
        "slug": workspace.slug,
        "plan": workspace.plan,
        "plan_status": workspace.plan_status,
        "onboarding_completed": workspace.onboarding_completed,
        "role": role,
    }


# ----------------------------------------------------------------------
# Users
# ----------------------------------------------------------------------


async def create_user(email: str, password: str | None, full_name: str = "") -> User:
    email = normalize_email(email)
    if password is not None:
        problem = validate_password(password)
        if problem:
            raise bad_request(problem, "WEAK_PASSWORD")
    user = User(
        email=email,
        full_name=(full_name or "").strip()[:200],
        password_hash=hash_password(password) if password else None,
    )
    try:
        async with session_scope() as session:
            session.add(user)
    except IntegrityError:
        raise conflict("An account with this e-mail already exists.", "EMAIL_TAKEN")
    return user


async def authenticate(email: str, password: str) -> User:
    try:
        email = normalize_email(email)
    except Exception:
        raise unauthorized("Incorrect e-mail or password.")
    async with session_scope() as session:
        user = await session.scalar(select(User).where(User.email == email))
        if user is None:
            verify_password(password, DUMMY_HASH)  # similar timing
            raise unauthorized("Incorrect e-mail or password.")
        if not user.is_active or not verify_password(password, user.password_hash):
            raise unauthorized("Incorrect e-mail or password.")
        user.last_login_at = datetime.now(timezone.utc)
    return user


async def get_user(user_id: str) -> User | None:
    async with session_scope() as session:
        return await session.get(User, user_id)


async def find_or_create_google_user(sub: str, email: str, full_name: str) -> User:
    email = normalize_email(email)
    async with session_scope() as session:
        user = await session.scalar(select(User).where(User.google_sub == sub))
        if user is None:
            user = await session.scalar(select(User).where(User.email == email))
            if user is not None:
                user.google_sub = sub
            else:
                user = User(email=email, full_name=full_name[:200], google_sub=sub)
                session.add(user)
        user.last_login_at = datetime.now(timezone.utc)
    return user


async def change_password(user_id: str, current: str | None, new: str) -> User:
    problem = validate_password(new)
    if problem:
        raise bad_request(problem, "WEAK_PASSWORD")
    async with session_scope() as session:
        user = await session.get(User, user_id)
        if user is None:
            raise unauthorized()
        if user.password_hash and not verify_password(current or "", user.password_hash):
            raise bad_request("Current password is incorrect.", "WRONG_PASSWORD")
        user.password_hash = hash_password(new)
        # Signs out every other session.
        user.session_version += 1
    return user


# ----------------------------------------------------------------------
# Workspaces
# ----------------------------------------------------------------------


async def owned_workspace_count(user_id: str) -> int:
    async with session_scope() as session:
        value = await session.scalar(
            select(func.count())
            .select_from(Membership)
            .where(Membership.user_id == user_id, Membership.role == roles.OWNER)
        )
    return int(value or 0)


async def create_workspace(user: User, name: str) -> dict[str, Any]:
    name = (name or "").strip()[:200]
    if not name:
        raise bad_request("Workspace name is required.", "NAME_REQUIRED")

    # The limit of the user's best existing plan applies (agencies on the
    # Agency plan may create unlimited client workspaces).
    memberships = await list_workspaces(user.id)
    owned = [ws for ws in memberships if ws["role"] == roles.OWNER]
    if owned:
        best = max(
            (get_plan(ws["plan"]) for ws in owned),
            key=lambda plan: plan.owned_workspaces or 10**9,
        )
        if best.owned_workspaces is not None and len(owned) >= best.owned_workspaces:
            raise UsageLimitError(
                "workspaces",
                best.owned_workspaces,
                best.name,
                f"Your {best.name} plan allows {best.owned_workspaces} workspace(s). "
                "Upgrade to add more.",
            )

    workspace = Workspace(name=name, slug=_slugify(name), created_by=user.id)
    async with session_scope() as session:
        session.add(workspace)
        await session.flush()
        session.add(Membership(workspace_id=workspace.id, user_id=user.id, role=roles.OWNER))
        session.add(
            CompanyProfile(
                workspace_id=workspace.id,
                data={**EMPTY_PROFILE, "company_name": name},
            )
        )
    return workspace_public(workspace, roles.OWNER)


async def list_workspaces(user_id: str) -> list[dict[str, Any]]:
    async with session_scope() as session:
        rows = (
            await session.execute(
                select(Workspace, Membership.role)
                .join(Membership, Membership.workspace_id == Workspace.id)
                .where(Membership.user_id == user_id)
                .order_by(Workspace.created_at)
            )
        ).all()
    return [workspace_public(workspace, role) for workspace, role in rows]


async def get_membership(workspace_id: str, user_id: str) -> tuple[Workspace, str] | None:
    async with session_scope() as session:
        row = (
            await session.execute(
                select(Workspace, Membership.role)
                .join(Membership, Membership.workspace_id == Workspace.id)
                .where(Membership.user_id == user_id, Workspace.id == workspace_id)
            )
        ).first()
    return (row[0], row[1]) if row else None


async def rename_workspace(workspace_id: str, name: str) -> Workspace:
    name = (name or "").strip()[:200]
    if not name:
        raise bad_request("Workspace name is required.", "NAME_REQUIRED")
    async with session_scope() as session:
        workspace = await session.get(Workspace, workspace_id)
        if workspace is None:
            raise not_found("Workspace")
        workspace.name = name
    return workspace


async def set_onboarding_completed(workspace_id: str, completed: bool = True) -> None:
    async with session_scope() as session:
        workspace = await session.get(Workspace, workspace_id)
        if workspace is not None:
            workspace.onboarding_completed = completed


# ----------------------------------------------------------------------
# Members
# ----------------------------------------------------------------------


async def list_members(workspace_id: str) -> list[dict[str, Any]]:
    async with session_scope() as session:
        rows = (
            await session.execute(
                select(User, Membership.role, Membership.created_at)
                .join(Membership, Membership.user_id == User.id)
                .where(Membership.workspace_id == workspace_id)
                .order_by(Membership.created_at)
            )
        ).all()
    return [
        {
            "user_id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": role,
            "joined_at": joined.isoformat() if joined else None,
        }
        for user, role, joined in rows
    ]


async def _owner_count(session, workspace_id: str) -> int:
    return int(
        await session.scalar(
            select(func.count())
            .select_from(Membership)
            .where(Membership.workspace_id == workspace_id, Membership.role == roles.OWNER)
        )
        or 0
    )


async def change_member_role(
    workspace_id: str, actor_role: str, target_user_id: str, new_role: str
) -> None:
    if new_role not in roles.ROLES:
        raise bad_request("Unknown role.", "INVALID_ROLE")
    if new_role == roles.OWNER and actor_role != roles.OWNER:
        raise forbidden("Only an owner can make someone an owner.")
    async with session_scope() as session:
        membership = await session.scalar(
            select(Membership).where(
                Membership.workspace_id == workspace_id, Membership.user_id == target_user_id
            )
        )
        if membership is None:
            raise not_found("Member")
        if membership.role == roles.OWNER and actor_role != roles.OWNER:
            raise forbidden("Only an owner can change another owner.")
        if (
            membership.role == roles.OWNER
            and new_role != roles.OWNER
            and await _owner_count(session, workspace_id) <= 1
        ):
            raise bad_request("A workspace needs at least one owner.", "LAST_OWNER")
        membership.role = new_role


async def remove_member(workspace_id: str, actor_role: str, target_user_id: str) -> None:
    async with session_scope() as session:
        membership = await session.scalar(
            select(Membership).where(
                Membership.workspace_id == workspace_id, Membership.user_id == target_user_id
            )
        )
        if membership is None:
            raise not_found("Member")
        if membership.role == roles.OWNER:
            if actor_role != roles.OWNER:
                raise forbidden("Only an owner can remove an owner.")
            if await _owner_count(session, workspace_id) <= 1:
                raise bad_request("A workspace needs at least one owner.", "LAST_OWNER")
        await session.delete(membership)


# ----------------------------------------------------------------------
# Invitations
# ----------------------------------------------------------------------


async def create_invitation(
    workspace_id: str, invited_by: str, email: str, role: str, member_limit: int | None
) -> tuple[Invitation, str]:
    email = normalize_email(email)
    if role not in roles.ASSIGNABLE_ROLES:
        raise bad_request("Invites can be for admin, editor or viewer.", "INVALID_ROLE")

    async with session_scope() as session:
        members = int(
            await session.scalar(
                select(func.count())
                .select_from(Membership)
                .where(Membership.workspace_id == workspace_id)
            )
            or 0
        )
        pending = int(
            await session.scalar(
                select(func.count())
                .select_from(Invitation)
                .where(
                    Invitation.workspace_id == workspace_id,
                    Invitation.accepted_at.is_(None),
                    Invitation.expires_at > datetime.now(timezone.utc),
                )
            )
            or 0
        )
        if member_limit is not None and members + pending >= member_limit:
            raise UsageLimitError(
                "members",
                member_limit,
                "current",
                f"Your plan allows {member_limit} members (including pending invites). "
                "Upgrade to add more.",
            )
        already = await session.scalar(
            select(Membership)
            .join(User, User.id == Membership.user_id)
            .where(Membership.workspace_id == workspace_id, User.email == email)
        )
        if already is not None:
            raise conflict("This person is already a member.", "ALREADY_MEMBER")

        token, token_hash = new_invite_token()
        invitation = Invitation(
            workspace_id=workspace_id,
            email=email,
            role=role,
            token_hash=token_hash,
            invited_by=invited_by,
            expires_at=datetime.now(timezone.utc) + timedelta(days=INVITE_TTL_DAYS),
        )
        session.add(invitation)
    return invitation, token


async def list_invitations(workspace_id: str) -> list[dict[str, Any]]:
    async with session_scope() as session:
        rows = (
            await session.scalars(
                select(Invitation)
                .where(Invitation.workspace_id == workspace_id, Invitation.accepted_at.is_(None))
                .order_by(Invitation.created_at.desc())
            )
        ).all()
    now = datetime.now(timezone.utc)
    return [
        {
            "id": row.id,
            "email": row.email,
            "role": row.role,
            "expires_at": row.expires_at.isoformat(),
            "expired": _aware(row.expires_at) < now,
        }
        for row in rows
    ]


async def revoke_invitation(workspace_id: str, invitation_id: str) -> None:
    async with session_scope() as session:
        invitation = await session.scalar(
            select(Invitation).where(
                Invitation.id == invitation_id, Invitation.workspace_id == workspace_id
            )
        )
        if invitation is None:
            raise not_found("Invitation")
        await session.delete(invitation)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


async def preview_invitation(token: str) -> dict[str, Any]:
    async with session_scope() as session:
        row = (
            await session.execute(
                select(Invitation, Workspace.name)
                .join(Workspace, Workspace.id == Invitation.workspace_id)
                .where(Invitation.token_hash == hash_token(token))
            )
        ).first()
    if row is None:
        raise not_found("Invitation")
    invitation, workspace_name = row
    return {
        "workspace_name": workspace_name,
        "email": invitation.email,
        "role": invitation.role,
        "expired": _aware(invitation.expires_at) < datetime.now(timezone.utc),
        "accepted": invitation.accepted_at is not None,
    }


async def accept_invitation(token: str, user: User) -> dict[str, Any]:
    async with session_scope() as session:
        invitation = await session.scalar(
            select(Invitation).where(Invitation.token_hash == hash_token(token)).with_for_update()
        )
        if invitation is None or invitation.accepted_at is not None:
            raise not_found("Invitation")
        if _aware(invitation.expires_at) < datetime.now(timezone.utc):
            raise bad_request("This invitation has expired.", "INVITE_EXPIRED")
        if invitation.email != user.email:
            raise forbidden("This invitation was sent to a different e-mail address.")
        existing = await session.scalar(
            select(Membership).where(
                Membership.workspace_id == invitation.workspace_id,
                Membership.user_id == user.id,
            )
        )
        if existing is None:
            session.add(
                Membership(
                    workspace_id=invitation.workspace_id,
                    user_id=user.id,
                    role=invitation.role,
                )
            )
        invitation.accepted_at = datetime.now(timezone.utc)
        workspace = await session.get(Workspace, invitation.workspace_id)
        role = existing.role if existing is not None else invitation.role
    assert workspace is not None
    return workspace_public(workspace, role)
