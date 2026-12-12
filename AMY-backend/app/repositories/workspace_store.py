"""
Workspace-scoped data store backed by the ``records`` table.

Keeps the method names of the former in-memory store so agents and
services read naturally, but every method is async and every query is
filtered by the workspace id given at construction. There is no way to
read another workspace's data through this class.
"""

import copy
import time
from datetime import datetime, timezone
from typing import Any, Callable
from uuid import uuid4

from sqlalchemy import delete, func, select, update

from app.core.tenancy import current_brand_id
from app.db.models import CompanyProfile, Record
from app.db.session import session_scope
from app.repositories.company_profile import normalize_profile

# Record kinds
TASK = "task"
POST = "post"
RESEARCH = "research"
MEMORY = "memory"
COMPETITOR = "competitor"
KEYWORD = "keyword"
ASSET = "asset"
SCHEDULED_POST = "scheduled_post"
PUBLISH_ATTEMPT = "publish_attempt"
ANALYTICS = "analytics"
NOTIFICATION = "notification"
RECURRING = "recurring"
WATCH = "watch"
COMPETITOR_REPORT = "competitor_report"
TREND_SCAN = "trend_scan"
EXPERIMENT = "experiment"
BRAND = "brand"
APPROVAL_LINK = "approval_link"
COMMENT = "comment"

# Kinds whose ``due_at`` column mirrors a field of the document (used by the scheduler).
DUE_FIELDS = {SCHEDULED_POST: "scheduled_at", RECURRING: "next_run_at"}

DEFAULT_LIST_LIMIT = 200


def _parse_due(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        due = value
    else:
        due = datetime.fromisoformat(str(value))
    if due.tzinfo is None:
        due = due.replace(tzinfo=timezone.utc)
    return due


class WorkspaceStore:
    def __init__(self, workspace_id: str) -> None:
        if not workspace_id:
            raise ValueError("workspace_id is required")
        self.workspace_id = workspace_id

    # ------------------------------------------------------------------
    # Generic record operations
    # ------------------------------------------------------------------

    async def _add(self, kind: str, data: dict[str, Any]) -> dict[str, Any]:
        doc = copy.deepcopy(data)
        doc.setdefault("id", str(uuid4()))
        doc.setdefault("created_at", time.time())
        async with session_scope() as session:
            session.add(
                Record(
                    id=doc["id"],
                    workspace_id=self.workspace_id,
                    kind=kind,
                    status=doc.get("status"),
                    due_at=_parse_due(doc.get(DUE_FIELDS[kind])) if kind in DUE_FIELDS else None,
                    data=doc,
                )
            )
        return doc

    async def _get(self, kind: str, record_id: str) -> dict[str, Any] | None:
        async with session_scope() as session:
            row = await session.scalar(
                select(Record.data).where(
                    Record.workspace_id == self.workspace_id,
                    Record.kind == kind,
                    Record.id == record_id,
                )
            )
        return dict(row) if row is not None else None

    async def _list(
        self,
        kind: str,
        *,
        status: str | None = None,
        limit: int = DEFAULT_LIST_LIMIT,
        newest_first: bool = False,
    ) -> list[dict[str, Any]]:
        query = select(Record.data).where(
            Record.workspace_id == self.workspace_id,
            Record.kind == kind,
        )
        if status:
            query = query.where(Record.status == status)
        # Fetch the newest `limit`, return them in the requested order.
        query = query.order_by(Record.created_at.desc()).limit(limit)
        async with session_scope() as session:
            rows = [dict(row) for row in (await session.scalars(query)).all()]
        return rows if newest_first else list(reversed(rows))

    async def _update(
        self,
        kind: str,
        record_id: str,
        updates: dict[str, Any],
        *,
        expected_status: set[str] | None = None,
    ) -> dict[str, Any] | None:
        async with session_scope() as session:
            record = await session.scalar(
                select(Record)
                .where(
                    Record.workspace_id == self.workspace_id,
                    Record.kind == kind,
                    Record.id == record_id,
                )
                .with_for_update()
            )
            if record is None:
                return None
            if expected_status is not None and record.status not in expected_status:
                return None
            doc = {**record.data, **copy.deepcopy(updates)}
            record.data = doc
            record.status = doc.get("status")
            if kind in DUE_FIELDS and DUE_FIELDS[kind] in updates:
                record.due_at = _parse_due(doc.get(DUE_FIELDS[kind]))
        return doc

    async def _delete(self, kind: str, record_id: str) -> bool:
        async with session_scope() as session:
            result = await session.execute(
                delete(Record).where(
                    Record.workspace_id == self.workspace_id,
                    Record.kind == kind,
                    Record.id == record_id,
                )
            )
        return bool(result.rowcount)

    async def count(self, kind: str, status: str | None = None) -> int:
        query = select(func.count()).select_from(Record).where(
            Record.workspace_id == self.workspace_id,
            Record.kind == kind,
        )
        if status:
            query = query.where(Record.status == status)
        async with session_scope() as session:
            return int(await session.scalar(query) or 0)

    # ------------------------------------------------------------------
    # Tasks
    # ------------------------------------------------------------------

    async def create_task(
        self,
        command: str,
        task_type: str,
        priority: str = "normal",
        created_by: str | None = None,
    ) -> dict[str, Any]:
        return await self._add(
            TASK,
            {
                "command": command,
                "task_type": task_type,
                "status": "CREATED",
                "progress": 0,
                "priority": priority,
                "result": None,
                "error": None,
                "created_by": created_by,
            },
        )

    async def get_task(self, task_id: str) -> dict[str, Any] | None:
        return await self._get(TASK, task_id)

    async def list_tasks(self, limit: int = 100, newest_first: bool = False) -> list[dict[str, Any]]:
        return await self._list(TASK, limit=limit, newest_first=newest_first)

    async def update_task(self, task_id: str, **updates: Any) -> dict[str, Any] | None:
        return await self._update(TASK, task_id, updates)

    async def update_task_if(
        self, task_id: str, allowed_status: set[str], **updates: Any
    ) -> dict[str, Any] | None:
        """Update only while the task is in one of ``allowed_status``."""

        return await self._update(TASK, task_id, updates, expected_status=allowed_status)

    # ------------------------------------------------------------------
    # Posts
    # ------------------------------------------------------------------

    async def add_post(self, post: dict[str, Any]) -> dict[str, Any]:
        return await self._add(POST, post)

    async def get_post(self, post_id: str) -> dict[str, Any] | None:
        return await self._get(POST, post_id)

    async def update_post(self, post_id: str, **updates: Any) -> dict[str, Any] | None:
        return await self._update(POST, post_id, updates)

    async def update_post_if(
        self, post_id: str, allowed_status: set[str], **updates: Any
    ) -> dict[str, Any] | None:
        return await self._update(POST, post_id, updates, expected_status=allowed_status)

    async def list_posts(self, status: str | None = None, limit: int = DEFAULT_LIST_LIMIT):
        return await self._list(POST, status=status, limit=limit)

    async def delete_post(self, post_id: str) -> bool:
        return await self._delete(POST, post_id)

    # ------------------------------------------------------------------
    # Research / competitors / keywords
    # ------------------------------------------------------------------

    async def add_research(self, research: dict[str, Any]) -> dict[str, Any]:
        return await self._add(RESEARCH, research)

    async def get_research(self, research_id: str) -> dict[str, Any] | None:
        return await self._get(RESEARCH, research_id)

    async def list_research(self, limit: int = DEFAULT_LIST_LIMIT) -> list[dict[str, Any]]:
        return await self._list(RESEARCH, limit=limit)

    async def update_research(self, research_id: str, **updates: Any) -> dict[str, Any] | None:
        return await self._update(RESEARCH, research_id, updates)

    async def delete_research(self, research_id: str) -> bool:
        return await self._delete(RESEARCH, research_id)

    # Competitor watch / trend radar ------------------------------------

    async def add_watch(self, item: dict[str, Any]) -> dict[str, Any]:
        return await self._add(WATCH, item)

    async def list_watches(self, limit: int = 50) -> list[dict[str, Any]]:
        return await self._list(WATCH, limit=limit)

    async def update_watch(self, watch_id: str, **updates: Any) -> dict[str, Any] | None:
        return await self._update(WATCH, watch_id, updates)

    async def delete_watch(self, watch_id: str) -> bool:
        return await self._delete(WATCH, watch_id)

    async def add_experiment(self, item: dict[str, Any]) -> dict[str, Any]:
        return await self._add(EXPERIMENT, item)

    async def list_experiments(self, limit: int = 50) -> list[dict[str, Any]]:
        return await self._list(EXPERIMENT, limit=limit)

    async def get_experiment(self, experiment_id: str) -> dict[str, Any] | None:
        return await self._get(EXPERIMENT, experiment_id)

    async def delete_experiment(self, experiment_id: str) -> bool:
        return await self._delete(EXPERIMENT, experiment_id)

    async def add_brand(self, item: dict[str, Any]) -> dict[str, Any]:
        return await self._add(BRAND, item)

    async def list_brands(self, limit: int = 50) -> list[dict[str, Any]]:
        return await self._list(BRAND, limit=limit)

    async def get_brand(self, brand_id: str) -> dict[str, Any] | None:
        return await self._get(BRAND, brand_id)

    async def update_brand(self, brand_id: str, **updates: Any) -> dict[str, Any] | None:
        return await self._update(BRAND, brand_id, updates)

    async def delete_brand(self, brand_id: str) -> bool:
        return await self._delete(BRAND, brand_id)

    async def add_approval_link(self, item: dict[str, Any]) -> dict[str, Any]:
        return await self._add(APPROVAL_LINK, item)

    async def list_approval_links(self, limit: int = 500) -> list[dict[str, Any]]:
        return await self._list(APPROVAL_LINK, limit=limit)

    async def update_approval_link(
        self, link_id: str, expected_status: set[str] | None = None, **updates: Any
    ) -> dict[str, Any] | None:
        return await self._update(APPROVAL_LINK, link_id, updates, expected_status=expected_status)

    async def add_comment(self, item: dict[str, Any]) -> dict[str, Any]:
        return await self._add(COMMENT, item)

    async def list_comments(self, limit: int = 500) -> list[dict[str, Any]]:
        return await self._list(COMMENT, limit=limit)

    async def get_comment(self, comment_id: str) -> dict[str, Any] | None:
        return await self._get(COMMENT, comment_id)

    async def update_comment(self, comment_id: str, **updates: Any) -> dict[str, Any] | None:
        return await self._update(COMMENT, comment_id, updates)

    async def delete_comment(self, comment_id: str) -> bool:
        return await self._delete(COMMENT, comment_id)

    async def add_competitor_report(self, item: dict[str, Any]) -> dict[str, Any]:
        return await self._add(COMPETITOR_REPORT, item)

    async def list_competitor_reports(self, limit: int = 20) -> list[dict[str, Any]]:
        return await self._list(COMPETITOR_REPORT, limit=limit, newest_first=True)

    async def add_trend_scan(self, item: dict[str, Any]) -> dict[str, Any]:
        return await self._add(TREND_SCAN, item)

    async def list_trend_scans(self, limit: int = 20) -> list[dict[str, Any]]:
        return await self._list(TREND_SCAN, limit=limit, newest_first=True)

    async def add_competitor(self, item: dict[str, Any]) -> dict[str, Any]:
        return await self._add(COMPETITOR, item)

    async def list_competitors(self, limit: int = DEFAULT_LIST_LIMIT) -> list[dict[str, Any]]:
        return await self._list(COMPETITOR, limit=limit)

    async def add_keyword(self, item: dict[str, Any]) -> dict[str, Any]:
        return await self._add(KEYWORD, item)

    async def list_keywords(self, limit: int = DEFAULT_LIST_LIMIT) -> list[dict[str, Any]]:
        return await self._list(KEYWORD, limit=limit)

    # ------------------------------------------------------------------
    # Memory
    # ------------------------------------------------------------------

    async def add_memory(self, memory: dict[str, Any]) -> dict[str, Any]:
        return await self._add(MEMORY, memory)

    async def get_memory(self, memory_id: str) -> dict[str, Any] | None:
        return await self._get(MEMORY, memory_id)

    async def list_memory(self, limit: int = 500) -> list[dict[str, Any]]:
        return await self._list(MEMORY, limit=limit)

    async def delete_memory(self, memory_id: str) -> bool:
        return await self._delete(MEMORY, memory_id)

    # ------------------------------------------------------------------
    # Assets
    # ------------------------------------------------------------------

    async def add_asset(self, asset: dict[str, Any]) -> dict[str, Any]:
        created = await self._add(ASSET, asset)
        from app.services import usage_service

        if asset.get("asset_type") in usage_service.GENERATED_ASSET_TYPES:
            await usage_service.record(self.workspace_id, usage_service.IMAGES)
        return created

    async def get_asset(self, asset_id: str) -> dict[str, Any] | None:
        return await self._get(ASSET, asset_id)

    async def list_assets(self, limit: int = DEFAULT_LIST_LIMIT) -> list[dict[str, Any]]:
        return await self._list(ASSET, limit=limit)

    async def update_asset(self, asset_id: str, **updates: Any) -> dict[str, Any] | None:
        return await self._update(ASSET, asset_id, updates)

    # ------------------------------------------------------------------
    # Scheduled posts
    # ------------------------------------------------------------------

    async def add_scheduled_post(self, item: dict[str, Any]) -> dict[str, Any]:
        return await self._add(SCHEDULED_POST, item)

    async def get_scheduled_post(self, scheduled_id: str) -> dict[str, Any] | None:
        return await self._get(SCHEDULED_POST, scheduled_id)

    async def update_scheduled_post(self, scheduled_id: str, **updates: Any):
        return await self._update(SCHEDULED_POST, scheduled_id, updates)

    async def update_scheduled_post_if(
        self, scheduled_id: str, allowed_status: set[str], **updates: Any
    ):
        return await self._update(
            SCHEDULED_POST, scheduled_id, updates, expected_status=allowed_status
        )

    async def list_scheduled_posts(self, limit: int = DEFAULT_LIST_LIMIT):
        return await self._list(SCHEDULED_POST, limit=limit)

    # ------------------------------------------------------------------
    # Publish attempts / analytics
    # ------------------------------------------------------------------

    async def add_publish_attempt(self, attempt: dict[str, Any]) -> dict[str, Any]:
        return await self._add(PUBLISH_ATTEMPT, attempt)

    async def list_publish_attempts(self, limit: int = DEFAULT_LIST_LIMIT):
        return await self._list(PUBLISH_ATTEMPT, limit=limit)

    async def add_analytics(self, record: dict[str, Any]) -> dict[str, Any]:
        return await self._add(ANALYTICS, record)

    async def list_analytics(self, limit: int = DEFAULT_LIST_LIMIT):
        return await self._list(ANALYTICS, limit=limit)

    # ------------------------------------------------------------------
    # Notifications / recurring tasks
    # ------------------------------------------------------------------

    async def add_notification(self, item: dict[str, Any]) -> dict[str, Any]:
        return await self._add(NOTIFICATION, item)

    async def get_notification(self, notification_id: str) -> dict[str, Any] | None:
        return await self._get(NOTIFICATION, notification_id)

    async def update_notification(self, notification_id: str, **updates: Any):
        return await self._update(NOTIFICATION, notification_id, updates)

    async def list_notifications(self, limit: int = 50) -> list[dict[str, Any]]:
        return await self._list(NOTIFICATION, limit=limit, newest_first=True)

    async def add_recurring(self, item: dict[str, Any]) -> dict[str, Any]:
        return await self._add(RECURRING, item)

    async def get_recurring(self, recurring_id: str) -> dict[str, Any] | None:
        return await self._get(RECURRING, recurring_id)

    async def update_recurring(self, recurring_id: str, **updates: Any):
        return await self._update(RECURRING, recurring_id, updates)

    async def list_recurring(self, limit: int = 100) -> list[dict[str, Any]]:
        return await self._list(RECURRING, limit=limit)

    async def delete_recurring(self, recurring_id: str) -> bool:
        return await self._delete(RECURRING, recurring_id)

    # ------------------------------------------------------------------
    # Company profile
    # ------------------------------------------------------------------

    async def get_company_profile(self, raw: bool = False) -> dict[str, Any]:
        """The workspace profile; with an active brand (agencies) its settings override it.

        ``raw=True`` returns the workspace profile itself (for editing it)."""

        async with session_scope() as session:
            row = await session.get(CompanyProfile, self.workspace_id)
            data = dict(row.data) if row is not None else {}
        brand_id = None if raw else current_brand_id()
        if brand_id:
            brand = await self._get(BRAND, brand_id)
            if brand:
                overrides = brand.get("profile") or {}
                data.update({k: v for k, v in overrides.items() if v not in ("", [], None)})
        return normalize_profile(data)

    async def update_company_profile(self, **updates: Any) -> dict[str, Any]:
        async with session_scope() as session:
            row = await session.get(CompanyProfile, self.workspace_id, with_for_update=True)
            current = dict(row.data) if row is not None else {}
            merged = normalize_profile({**current, **updates})
            if row is None:
                session.add(CompanyProfile(workspace_id=self.workspace_id, data=merged))
            else:
                row.data = merged
        return merged


# ----------------------------------------------------------------------
# Cross-workspace helpers (scheduler only)
# ----------------------------------------------------------------------


async def claim_due_scheduled_posts(now: datetime, limit: int = 20) -> list[tuple[str, dict]]:
    """
    Atomically move due SCHEDULED entries to PUBLISHING and return them.

    Safe with several workers: the conditional UPDATE lets exactly one
    worker claim each entry.
    """

    async with session_scope() as session:
        candidates = (
            await session.execute(
                select(Record.id, Record.workspace_id)
                .where(
                    Record.kind == SCHEDULED_POST,
                    Record.status == "SCHEDULED",
                    Record.due_at <= now,
                )
                .order_by(Record.due_at)
                .limit(limit)
            )
        ).all()

    claimed: list[tuple[str, dict]] = []
    for record_id, workspace_id in candidates:
        async with session_scope() as session:
            result = await session.execute(
                update(Record)
                .where(Record.id == record_id, Record.status == "SCHEDULED")
                .values(status="PUBLISHING")
            )
            if not result.rowcount:
                continue
            record = await session.get(Record, record_id)
            assert record is not None
            record.data = {**record.data, "status": "PUBLISHING"}
            claimed.append((workspace_id, dict(record.data)))
    return claimed


async def claim_due_recurring(
    now: datetime, next_run: Callable[[dict[str, Any], datetime], datetime], limit: int = 20
) -> list[tuple[str, dict]]:
    """
    Claim due ACTIVE recurring tasks by moving their ``due_at`` to the next run.

    The conditional UPDATE (same id and same old ``due_at``) lets exactly one
    worker claim each run. Returns ``(workspace_id, document before the run)``.
    """

    async with session_scope() as session:
        candidates = (
            await session.execute(
                select(Record.id, Record.workspace_id, Record.due_at, Record.data)
                .where(Record.kind == RECURRING, Record.status == "ACTIVE", Record.due_at <= now)
                .order_by(Record.due_at)
                .limit(limit)
            )
        ).all()

    claimed: list[tuple[str, dict]] = []
    for record_id, workspace_id, due_at, data in candidates:
        doc = dict(data)
        following = next_run(doc, now)
        new_doc = {**doc, "next_run_at": following.isoformat(), "last_run_at": now.isoformat()}
        async with session_scope() as session:
            result = await session.execute(
                update(Record)
                .where(Record.id == record_id, Record.status == "ACTIVE", Record.due_at == due_at)
                .values(due_at=following, data=new_doc)
            )
            if result.rowcount:
                claimed.append((workspace_id, doc))
    return claimed


async def find_record_any_workspace(kind: str, record_id: str) -> tuple[str, dict[str, Any]] | None:
    """Look a record up by id across workspaces (public approval links only).

    Callers must verify a secret before using the result and then bind the
    returned workspace with ``tenant(...)``."""

    async with session_scope() as session:
        row = await session.execute(
            select(Record.workspace_id, Record.data).where(Record.kind == kind, Record.id == record_id)
        )
        found = row.first()
    return (found[0], dict(found[1])) if found else None
