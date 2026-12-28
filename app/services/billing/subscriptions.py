import json
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import PLAN_FREE, PLAN_PRO, STRIPE_ENABLED
from app.models import Plan, Subscription, User
from app.repositories.billing import PlanRepository, SubscriptionRepository
from app.services.roles import is_super_admin
from app.utils.time import as_utc, utcnow

ALL_TOOL_IDS = ("links", "qr", "meta", "sitemap", "keywords", "clone", "cloaking", "amp")

DEFAULT_PLANS = (
    {
        "slug": PLAN_FREE,
        "name": "Free",
        "description": "Short links with full click statistics",
        "price_cents": 0,
        "billing_interval": "month",
        "tools": ["links"],
        "sort_order": 0,
    },
    {
        "slug": PLAN_PRO,
        "name": "Pro",
        "description": "Every tool in the toolkit",
        "price_cents": 100,
        "billing_interval": "month",
        "tools": list(ALL_TOOL_IDS),
        "sort_order": 1,
    },
)


def _plan_period_end(interval: str) -> datetime:
    if interval == "year":
        return utcnow() + timedelta(days=365)
    return utcnow() + timedelta(days=30)


def _subscription_is_active(subscription: Subscription) -> bool:
    if subscription.status != "active":
        return False
    expires_at = as_utc(subscription.expires_at)
    if expires_at and expires_at <= utcnow():
        return False
    return True


def plan_to_dict(plan: Plan) -> dict:
    return {
        "slug": plan.slug,
        "name": plan.name,
        "description": plan.description,
        "price_cents": plan.price_cents,
        "billing_interval": plan.billing_interval,
        "tools": plan.tools,
        "sort_order": plan.sort_order,
    }


class SubscriptionService:
    """Plans, and which tools each user can open. Raises ValueError for refused changes."""

    def __init__(self, db: Session):
        self.repository = SubscriptionRepository(db)
        self.plan_repository = PlanRepository(db)

    def list_plans(self) -> list[dict]:
        return [plan_to_dict(plan) for plan in self.plan_repository.list_active()]

    def seed_plans(self) -> None:
        """Reset the plans in the database to DEFAULT_PLANS."""
        for spec in DEFAULT_PLANS:
            values = {key: value for key, value in spec.items() if key != "tools"}
            self.plan_repository.upsert(
                **values, tools_json=json.dumps(spec["tools"]), is_active=True
            )

    def backfill(self) -> None:
        """Give users without a subscription the Free plan, and admins Pro."""
        free_plan = self.plan_repository.get_active(PLAN_FREE)
        pro_plan = self.plan_repository.get_active(PLAN_PRO)
        if not free_plan:
            return
        for user in self.repository.list_users_without():
            plan = pro_plan if is_super_admin(user) and pro_plan else free_plan
            self.repository.create(user.id, plan.id)

    def ensure_subscription(self, user: User) -> Subscription:
        """The user's subscription; new users start on the Free plan."""
        existing = self.repository.get_for_user(user.id)
        if existing:
            return existing

        plan = self.plan_repository.get_active(PLAN_FREE)
        if not plan:
            raise ValueError(f"Plan '{PLAN_FREE}' not found")
        return self.repository.create(user.id, plan.id)

    def accessible_tools(self, user: User) -> list[str]:
        if is_super_admin(user):
            return list(ALL_TOOL_IDS)

        subscription = self.repository.get_for_user(user.id)
        if subscription and _subscription_is_active(subscription):
            return subscription.plan.tools if subscription.plan else []

        free_plan = self.plan_repository.get_active(PLAN_FREE)
        return free_plan.tools if free_plan else []

    def can_access_tool(self, user: User, tool_id: str) -> bool:
        return tool_id in self.accessible_tools(user)

    def describe(self, user: User) -> dict:
        subscription = self.ensure_subscription(user)
        plan = subscription.plan
        return {
            "plan_slug": plan.slug if plan else PLAN_FREE,
            "plan_name": plan.name if plan else "Free",
            "status": subscription.status if _subscription_is_active(subscription) else "expired",
            "started_at": subscription.started_at,
            "expires_at": subscription.expires_at,
            "cancelled_at": subscription.cancelled_at,
            "accessible_tools": self.accessible_tools(user),
            "stripe_managed": bool(subscription.stripe_subscription_id),
        }

    def subscribe(self, user: User, plan_slug: str) -> Subscription:
        plan = self.plan_repository.get_active(plan_slug)
        if not plan:
            raise ValueError("Plan not found")
        if plan.slug == PLAN_PRO and STRIPE_ENABLED:
            raise ValueError("Use Stripe checkout to upgrade to Pro")

        subscription = self.repository.get_for_user(user.id)
        if not subscription:
            subscription = Subscription(user_id=user.id)
        else:
            subscription.cancelled_at = None
            subscription.started_at = utcnow()
        subscription.plan_id = plan.id
        subscription.status = "active"
        subscription.expires_at = (
            _plan_period_end(plan.billing_interval) if plan.price_cents > 0 else None
        )
        return self.repository.save(subscription)

    def assign_plan(self, user: User, plan_slug: str) -> Subscription:
        """Chosen by an admin. Super admins always keep Pro."""
        if (
            is_super_admin(user)
            and plan_slug == PLAN_FREE
            and self.plan_repository.get_active(PLAN_PRO)
        ):
            plan_slug = PLAN_PRO
        return self.subscribe(user, plan_slug)

    def cancel(self, user: User) -> Subscription:
        """Back to the Free plan at once. Paid plans go through StripeService.cancel."""
        subscription = self.repository.get_for_user(user.id)
        if not subscription:
            raise ValueError("No active subscription")
        free_plan = self.plan_repository.get_active(PLAN_FREE)
        if not free_plan:
            raise ValueError("Free plan not configured")

        subscription.plan_id = free_plan.id
        subscription.status = "active"
        subscription.cancelled_at = utcnow()
        subscription.expires_at = None
        return self.repository.save(subscription)
