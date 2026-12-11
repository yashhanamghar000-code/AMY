"""Workspace roles and what they may do."""

OWNER = "owner"
ADMIN = "admin"
EDITOR = "editor"
VIEWER = "viewer"

ROLES = (OWNER, ADMIN, EDITOR, VIEWER)
ASSIGNABLE_ROLES = (ADMIN, EDITOR, VIEWER)

_RANK = {VIEWER: 1, EDITOR: 2, ADMIN: 3, OWNER: 4}


def role_at_least(role: str | None, minimum: str) -> bool:
    return _RANK.get(role or "", 0) >= _RANK[minimum]


# Capability -> minimum role. Endpoints check capabilities, not roles.
CAPABILITIES = {
    "read": VIEWER,
    "run_agents": EDITOR,
    "edit_posts": EDITOR,
    "approve_posts": ADMIN,
    "publish_posts": ADMIN,
    "manage_linkedin": ADMIN,
    "manage_profile": ADMIN,
    "manage_members": ADMIN,
    "view_audit_log": ADMIN,
    "manage_models": ADMIN,
    "manage_billing": OWNER,
}


def can(role: str | None, capability: str) -> bool:
    return role_at_least(role, CAPABILITIES[capability])
