"""Per-workspace monthly usage counters and plan limit checks."""

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update

from app.billing.plans import get_plan
from app.core.exceptions import UsageLimitError
from app.db.models import Membership, Record, UsageCounter, Workspace
from app.db.session import session_scope

logger = logging.getLogger(__name__)

AI_RUNS = "ai_runs"
SCHEDULED_POSTS = "scheduled_posts"
# Counted only (no plan limit), for the monthly usage dashboard (G33).
IMAGES = "images"
GPU_TEXT_MS = "gpu_text_ms"
GPU_IMAGE_MS = "gpu_image_ms"
GENERATED_ASSET_TYPES = {"poster", "carousel", "background"}


def current_period(now: datetime | None = None) -> str:
    return (now or datetime.now(timezone.utc)).strftime("%Y-%m")


async def get_usage(workspace_id: str, metric: str) -> int:
    async with session_scope() as session:
        value = await session.scalar(
            select(UsageCounter.count).where(
                UsageCounter.workspace_id == workspace_id,
                UsageCounter.period == current_period(),
                UsageCounter.metric == metric,
            )
        )
    return int(value or 0)


async def consume(workspace_id: str, metric: str, amount: int = 1) -> int:
    """
    Check the plan limit and add ``amount`` atomically.

    Raises UsageLimitError when the limit would be exceeded. The guarded
    UPDATE makes concurrent requests safe across API instances.
    """

    period = current_period()
    async with session_scope() as session:
        workspace = await session.get(Workspace, workspace_id)
        plan = get_plan(workspace.plan if workspace else None)
        limit = _limit_for(plan, metric)

        await session.execute(
            _insert_ignore(session).values(
                workspace_id=workspace_id, period=period, metric=metric, count=0
            )
        )

        statement = (
            update(UsageCounter)
            .where(
                UsageCounter.workspace_id == workspace_id,
                UsageCounter.period == period,
                UsageCounter.metric == metric,
            )
            .values(count=UsageCounter.count + amount)
        )
        if limit is not None:
            statement = statement.where(UsageCounter.count + amount <= limit)
        result = await session.execute(statement)
        if not result.rowcount:
            raise UsageLimitError(metric, limit or 0, plan.name)

        value = await session.scalar(
            select(UsageCounter.count).where(
                UsageCounter.workspace_id == workspace_id,
                UsageCounter.period == period,
                UsageCounter.metric == metric,
            )
        )
    return int(value or 0)


async def refund(workspace_id: str, metric: str, amount: int = 1) -> None:
    async with session_scope() as session:
        await session.execute(
            update(UsageCounter)
            .where(
                UsageCounter.workspace_id == workspace_id,
                UsageCounter.period == current_period(),
                UsageCounter.metric == metric,
                UsageCounter.count >= amount,
            )
            .values(count=UsageCounter.count - amount)
        )


def _insert_ignore(session):
    """INSERT ... ON CONFLICT DO NOTHING for the current database."""

    if session.bind.dialect.name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    return insert(UsageCounter).on_conflict_do_nothing()


def _limit_for(plan, metric: str) -> int | None:
    if metric == AI_RUNS:
        return plan.ai_runs_per_month
    if metric == SCHEDULED_POSTS:
        return plan.scheduled_posts
    return None


async def member_count(workspace_id: str) -> int:
    async with session_scope() as session:
        value = await session.scalar(
            select(func.count()).select_from(Membership).where(Membership.workspace_id == workspace_id)
        )
    return int(value or 0)


async def usage_summary(workspace_id: str) -> dict:
    async with session_scope() as session:
        workspace = await session.get(Workspace, workspace_id)
    plan = get_plan(workspace.plan if workspace else None)
    return {
        "plan": plan.as_dict(),
        "plan_status": workspace.plan_status if workspace else "active",
        "period": current_period(),
        "usage": {
            AI_RUNS: {"used": await get_usage(workspace_id, AI_RUNS), "limit": plan.ai_runs_per_month},
            SCHEDULED_POSTS: {
                "used": await get_usage(workspace_id, SCHEDULED_POSTS),
                "limit": plan.scheduled_posts,
            },
            "members": {"used": await member_count(workspace_id), "limit": plan.members},
        },
    }


async def record(workspace_id: str | None, metric: str, amount: int = 1) -> None:
    """Add to a counter without a plan limit. Never raises: counting must not break the work."""

    if not workspace_id or amount <= 0:
        return
    try:
        async with session_scope() as session:
            await session.execute(
                _insert_ignore(session).values(
                    workspace_id=workspace_id, period=current_period(), metric=metric, count=0
                )
            )
            await session.execute(
                update(UsageCounter)
                .where(
                    UsageCounter.workspace_id == workspace_id,
                    UsageCounter.period == current_period(),
                    UsageCounter.metric == metric,
                )
                .values(count=UsageCounter.count + int(amount))
            )
    except Exception as exc:  # best effort
        logger.warning("Usage counter %s not updated (%s).", metric, type(exc).__name__)


def _periods(months: int, now: datetime) -> list[str]:
    periods, year, month = [], now.year, now.month
    for _ in range(months):
        periods.append(f"{year:04d}-{month:02d}")
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    return list(reversed(periods))


async def monthly(workspace_id: str, months: int = 6, now: datetime | None = None) -> dict:
    """Posts written, images made, AI runs and GPU time per calendar month (UTC)."""

    now = now or datetime.now(timezone.utc)
    periods = _periods(max(1, min(months, 12)), now)
    first = datetime.strptime(periods[0] + "-01", "%Y-%m-%d").replace(tzinfo=timezone.utc)
    async with session_scope() as session:
        workspace = await session.get(Workspace, workspace_id)
        counters = (await session.execute(
            select(UsageCounter.period, UsageCounter.metric, UsageCounter.count).where(
                UsageCounter.workspace_id == workspace_id, UsageCounter.period.in_(periods)
            )
        )).all()
        created = (await session.execute(
            select(Record.created_at).where(
                Record.workspace_id == workspace_id, Record.kind == "post",
                Record.created_at >= first - timedelta(days=1),
            )
        )).scalars().all()
    plan = get_plan(workspace.plan if workspace else None)
    rows = {p: {"period": p, "posts": 0, AI_RUNS: 0, SCHEDULED_POSTS: 0, IMAGES: 0,
                "gpu_text_seconds": 0, "gpu_image_seconds": 0} for p in periods}
    for created_at in created:
        moment = created_at if created_at.tzinfo else created_at.replace(tzinfo=timezone.utc)
        period = current_period(moment.astimezone(timezone.utc))
        if period in rows:
            rows[period]["posts"] += 1
    for period, metric, count in counters:
        row = rows[period]
        if metric == GPU_TEXT_MS:
            row["gpu_text_seconds"] = round(count / 1000)
        elif metric == GPU_IMAGE_MS:
            row["gpu_image_seconds"] = round(count / 1000)
        elif metric in (AI_RUNS, SCHEDULED_POSTS, IMAGES):
            row[metric] = int(count)
    return {
        "months": [rows[p] for p in periods],
        "limits": {AI_RUNS: plan.ai_runs_per_month, SCHEDULED_POSTS: plan.scheduled_posts},
        "plan": plan.name,
        "note": "Images and GPU time are counted from this version on. GPU time is how long AMY's jobs "
                "held the GPU on this server (not counted in demo mode).",
    }
