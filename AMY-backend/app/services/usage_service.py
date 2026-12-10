"""Per-workspace monthly usage counters and plan limit checks."""

from datetime import datetime, timezone

from sqlalchemy import func, select, update

from app.billing.plans import get_plan
from app.core.exceptions import UsageLimitError
from app.db.models import Membership, UsageCounter, Workspace
from app.db.session import session_scope

AI_RUNS = "ai_runs"
SCHEDULED_POSTS = "scheduled_posts"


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
