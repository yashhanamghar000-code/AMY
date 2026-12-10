"""Append-only audit log of security- and business-relevant actions."""

import logging
from typing import Any

from sqlalchemy import select

from app.core.tenancy import current_user_id, current_workspace_id_or_none
from app.db.models import AuditLog, User
from app.db.session import session_scope

logger = logging.getLogger(__name__)


async def record(
    action: str,
    *,
    target: str | None = None,
    details: dict[str, Any] | None = None,
    workspace_id: str | None = None,
    user_id: str | None = None,
    ip: str | None = None,
) -> None:
    """Write an audit entry. Never raises: auditing must not break the action."""

    try:
        async with session_scope() as session:
            session.add(
                AuditLog(
                    workspace_id=workspace_id or current_workspace_id_or_none(),
                    user_id=user_id or current_user_id(),
                    action=action,
                    target=target,
                    details=details or {},
                    ip=ip,
                )
            )
    except Exception:  # pragma: no cover - defensive
        logger.exception("Could not write audit log entry %s", action)


async def list_entries(workspace_id: str, limit: int = 100) -> list[dict[str, Any]]:
    async with session_scope() as session:
        rows = (
            await session.execute(
                select(AuditLog, User.email)
                .outerjoin(User, User.id == AuditLog.user_id)
                .where(AuditLog.workspace_id == workspace_id)
                .order_by(AuditLog.created_at.desc())
                .limit(limit)
            )
        ).all()
    return [
        {
            "id": row.id,
            "action": row.action,
            "target": row.target,
            "details": row.details,
            "user_id": row.user_id,
            "user_email": email,
            "created_at": row.created_at.isoformat(),
        }
        for row, email in rows
    ]
