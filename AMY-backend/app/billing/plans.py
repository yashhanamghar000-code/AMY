"""
Subscription plans and their monthly limits.

Limits are enforced by app.services.usage_service. ``None`` = unlimited.
Prices live in Stripe (STRIPE_PRICE_PRO / STRIPE_PRICE_AGENCY), not here.
"""

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Plan:
    key: str
    name: str
    ai_runs_per_month: int | None
    members: int | None
    owned_workspaces: int | None
    scheduled_posts: int | None
    features: tuple[str, ...]

    def as_dict(self) -> dict:
        data = asdict(self)
        data["features"] = list(self.features)
        return data


PLANS: dict[str, Plan] = {
    "free": Plan(
        key="free",
        name="Free",
        ai_runs_per_month=30,
        members=2,
        owned_workspaces=1,
        scheduled_posts=5,
        features=("All agents", "1 LinkedIn account", "Approval workflow"),
    ),
    "pro": Plan(
        key="pro",
        name="Pro",
        ai_runs_per_month=500,
        members=10,
        owned_workspaces=3,
        scheduled_posts=None,
        features=("Everything in Free", "Unlimited scheduling", "Team roles", "Audit log"),
    ),
    "agency": Plan(
        key="agency",
        name="Agency",
        ai_runs_per_month=3000,
        members=50,
        owned_workspaces=None,
        scheduled_posts=None,
        features=("Everything in Pro", "Unlimited client workspaces", "Priority support"),
    ),
}

DEFAULT_PLAN = "free"


def get_plan(key: str | None) -> Plan:
    return PLANS.get(key or DEFAULT_PLAN, PLANS[DEFAULT_PLAN])
