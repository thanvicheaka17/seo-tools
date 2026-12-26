import json
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import PLAN_FREE, PLAN_PRO, ROLE_SUPER_ADMIN
from app.services.roles import is_super_admin
from models import Plan, Subscription, User

ALL_TOOL_IDS = ("links", "qr", "meta", "sitemap", "keywords", "clone", "cloaking", "amp")

DEFAULT_PLANS = (
    {
        "slug": PLAN_FREE,
        "name": "Free",
        "description": "Link shortener with basic click tracking",
        "price_cents": 0,
        "billing_interval": "month",
        "tools": ["links"],
        "sort_order": 0,
    },
    {
        "slug": PLAN_PRO,
        "name": "Pro",
        "description": "Full access to every SEO tool",
        "price_cents": 1900,
        "billing_interval": "month",
        "tools": list(ALL_TOOL_IDS),
        "sort_order": 1,
    },
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _plan_period_end(interval: str) -> datetime:
    if interval == "year":
        return _utcnow() + timedelta(days=365)
    return _utcnow() + timedelta(days=30)


def seed_plans(db: Session) -> None:
    for spec in DEFAULT_PLANS:
        existing = db.query(Plan).filter(Plan.slug == spec["slug"]).first()
        tools_json = json.dumps(spec["tools"])
        if existing:
            existing.name = spec["name"]
            existing.description = spec["description"]
            existing.price_cents = spec["price_cents"]
            existing.billing_interval = spec["billing_interval"]
            existing.tools_json = tools_json
            existing.sort_order = spec["sort_order"]
            existing.is_active = True
        else:
            db.add(
                Plan(
                    slug=spec["slug"],
                    name=spec["name"],
                    description=spec["description"],
                    price_cents=spec["price_cents"],
                    billing_interval=spec["billing_interval"],
                    tools_json=tools_json,
                    sort_order=spec["sort_order"],
                    is_active=True,
                )
            )
    db.commit()


def get_plan_by_slug(db: Session, slug: str) -> Plan | None:
    return db.query(Plan).filter(Plan.slug == slug, Plan.is_active.is_(True)).first()


def list_active_plans(db: Session) -> list[Plan]:
    return db.query(Plan).filter(Plan.is_active.is_(True)).order_by(Plan.sort_order).all()


def get_user_subscription(db: Session, user: User) -> Subscription | None:
    return db.query(Subscription).filter(Subscription.user_id == user.id).first()


def ensure_user_subscription(db: Session, user: User, plan_slug: str = PLAN_FREE) -> Subscription:
    existing = get_user_subscription(db, user)
    if existing:
        return existing

    plan = get_plan_by_slug(db, plan_slug)
    if not plan:
        raise ValueError(f"Plan '{plan_slug}' not found")

    subscription = Subscription(user_id=user.id, plan_id=plan.id, status="active")
    db.add(subscription)
    db.commit()
    db.refresh(subscription)
    return subscription


def backfill_subscriptions(db: Session) -> None:
    free_plan = get_plan_by_slug(db, PLAN_FREE)
    pro_plan = get_plan_by_slug(db, PLAN_PRO)
    if not free_plan:
        return

    users = db.query(User).all()
    for user in users:
        if get_user_subscription(db, user):
            continue
        plan = pro_plan if is_super_admin(user) and pro_plan else free_plan
        db.add(Subscription(user_id=user.id, plan_id=plan.id, status="active"))
    db.commit()


def _subscription_is_active(subscription: Subscription) -> bool:
    if subscription.status != "active":
        return False
    expires_at = _as_utc(subscription.expires_at)
    if expires_at and expires_at <= _utcnow():
        return False
    return True


def get_accessible_tools(db: Session, user: User) -> list[str]:
    if is_super_admin(user):
        return list(ALL_TOOL_IDS)

    subscription = get_user_subscription(db, user)
    if not subscription or not _subscription_is_active(subscription):
        free_plan = get_plan_by_slug(db, PLAN_FREE)
        return free_plan.tools if free_plan else []

    plan = subscription.plan or db.query(Plan).filter(Plan.id == subscription.plan_id).first()
    return plan.tools if plan else []


def user_can_access_tool(db: Session, user: User, tool_id: str) -> bool:
    return tool_id in get_accessible_tools(db, user)


def subscription_to_dict(db: Session, user: User) -> dict:
    subscription = get_user_subscription(db, user)
    if not subscription:
        subscription = ensure_user_subscription(db, user)

    plan = subscription.plan or db.query(Plan).filter(Plan.id == subscription.plan_id).first()
    active = _subscription_is_active(subscription)

    return {
        "plan_slug": plan.slug if plan else PLAN_FREE,
        "plan_name": plan.name if plan else "Free",
        "status": subscription.status if active else "expired",
        "started_at": subscription.started_at,
        "expires_at": subscription.expires_at,
        "cancelled_at": subscription.cancelled_at,
        "accessible_tools": get_accessible_tools(db, user),
        "stripe_managed": bool(subscription.stripe_subscription_id),
    }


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


def subscribe_user(db: Session, user: User, plan_slug: str) -> Subscription:
    from app.services.stripe_service import is_stripe_configured

    plan = get_plan_by_slug(db, plan_slug)
    if not plan:
        raise ValueError("Plan not found")

    if plan.slug == PLAN_PRO and is_stripe_configured():
        raise ValueError("Use Stripe checkout to upgrade to Pro")

    subscription = get_user_subscription(db, user)
    if not subscription:
        subscription = Subscription(user_id=user.id, plan_id=plan.id, status="active")
        db.add(subscription)
    else:
        subscription.plan_id = plan.id
        subscription.status = "active"
        subscription.cancelled_at = None
        subscription.started_at = _utcnow()

    if plan.price_cents > 0:
        subscription.expires_at = _plan_period_end(plan.billing_interval)
    else:
        subscription.expires_at = None

    db.commit()
    db.refresh(subscription)
    return subscription


def cancel_subscription(db: Session, user: User) -> Subscription:
    from app.services.stripe_service import cancel_stripe_subscription, is_stripe_configured

    subscription = get_user_subscription(db, user)
    if not subscription:
        raise ValueError("No active subscription")

    if subscription.stripe_subscription_id and is_stripe_configured():
        if cancel_stripe_subscription(db, user):
            db.refresh(subscription)
            return subscription
        subscription.stripe_subscription_id = None

    free_plan = get_plan_by_slug(db, PLAN_FREE)
    if not free_plan:
        raise ValueError("Free plan not configured")

    subscription.plan_id = free_plan.id
    subscription.status = "active"
    subscription.cancelled_at = _utcnow()
    subscription.expires_at = None
    db.commit()
    db.refresh(subscription)
    return subscription


def assign_user_plan(db: Session, user: User, plan_slug: str) -> Subscription:
    if is_super_admin(user) and plan_slug == PLAN_FREE:
        pro_plan = get_plan_by_slug(db, PLAN_PRO)
        if pro_plan:
            plan_slug = PLAN_PRO
    return subscribe_user(db, user, plan_slug)
