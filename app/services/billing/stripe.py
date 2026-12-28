from datetime import datetime, timezone

import stripe
from sqlalchemy.orm import Session

from app.core.config import (
    PLAN_FREE,
    PLAN_PRO,
    PUBLIC_APP_URL,
    STRIPE_PRO_PRICE_ID,
    STRIPE_PUBLISHABLE_KEY,
    STRIPE_SECRET_KEY,
    STRIPE_WEBHOOK_SECRET,
)
from app.models import Subscription, User
from app.services.billing.subscriptions import (
    ensure_user_subscription,
    get_plan_by_slug,
    get_user_subscription,
)

stripe.api_key = STRIPE_SECRET_KEY


def is_stripe_configured() -> bool:
    return bool(STRIPE_SECRET_KEY and STRIPE_PUBLISHABLE_KEY)


def stripe_publishable_key() -> str:
    return STRIPE_PUBLISHABLE_KEY


def _utc_from_timestamp(value: int | None) -> datetime | None:
    if value is None:
        return None
    return datetime.fromtimestamp(value, tz=timezone.utc)


def get_or_create_stripe_customer(db: Session, user: User) -> str:
    if user.stripe_customer_id:
        return user.stripe_customer_id

    customer = stripe.Customer.create(
        email=user.email,
        name=user.full_name or user.email,
        metadata={"user_id": str(user.id)},
    )
    user.stripe_customer_id = customer.id
    db.commit()
    db.refresh(user)
    return customer.id


def sync_stripe_prices(db: Session) -> None:
    if not is_stripe_configured():
        return

    pro_plan = get_plan_by_slug(db, PLAN_PRO)
    if not pro_plan:
        return

    if STRIPE_PRO_PRICE_ID:
        pro_plan.stripe_price_id = STRIPE_PRO_PRICE_ID
        db.commit()
        return

    if pro_plan.stripe_price_id:
        return

    product = stripe.Product.create(
        name=pro_plan.name,
        description=pro_plan.description or "Full access to every SEO tool",
        metadata={"plan_slug": PLAN_PRO},
    )
    price = stripe.Price.create(
        product=product.id,
        unit_amount=pro_plan.price_cents,
        currency="usd",
        recurring={"interval": pro_plan.billing_interval},
        metadata={"plan_slug": PLAN_PRO},
    )
    pro_plan.stripe_price_id = price.id
    db.commit()


def create_checkout_session(db: Session, user: User, plan_slug: str) -> str:
    if not is_stripe_configured():
        raise ValueError("Stripe is not configured")

    plan = get_plan_by_slug(db, plan_slug)
    if not plan or plan.slug == PLAN_FREE:
        raise ValueError("Invalid paid plan")
    if not plan.stripe_price_id:
        raise ValueError("Stripe price is not configured for this plan")

    customer_id = get_or_create_stripe_customer(db, user)
    session = stripe.checkout.Session.create(
        customer=customer_id,
        mode="subscription",
        line_items=[{"price": plan.stripe_price_id, "quantity": 1}],
        success_url=f"{PUBLIC_APP_URL}/pricing?success=1",
        cancel_url=f"{PUBLIC_APP_URL}/pricing?cancelled=1",
        metadata={"user_id": str(user.id), "plan_slug": plan.slug},
        subscription_data={"metadata": {"user_id": str(user.id), "plan_slug": plan.slug}},
    )
    if not session.url:
        raise ValueError("Failed to create Stripe checkout session")
    return session.url


def create_billing_portal_session(db: Session, user: User) -> str:
    if not is_stripe_configured():
        raise ValueError("Stripe is not configured")
    if not user.stripe_customer_id:
        raise ValueError("No Stripe billing account found")

    session = stripe.billing_portal.Session.create(
        customer=user.stripe_customer_id,
        return_url=f"{PUBLIC_APP_URL}/pricing",
    )
    return session.url


def _sub_value(data, key: str):
    if isinstance(data, dict):
        return data.get(key)
    return getattr(data, key, None)


def apply_stripe_subscription(db: Session, user: User, stripe_subscription) -> Subscription:
    pro_plan = get_plan_by_slug(db, PLAN_PRO)
    free_plan = get_plan_by_slug(db, PLAN_FREE)
    if not pro_plan or not free_plan:
        raise ValueError("Plans are not configured")

    subscription = get_user_subscription(db, user) or ensure_user_subscription(db, user)
    status = _sub_value(stripe_subscription, "status")
    active_statuses = {"active", "trialing"}

    if status in active_statuses:
        subscription.plan_id = pro_plan.id
        subscription.status = "active"
        subscription.stripe_subscription_id = _sub_value(stripe_subscription, "id")
        subscription.cancelled_at = None
        started_at = _utc_from_timestamp(_sub_value(stripe_subscription, "start_date"))
        if started_at:
            subscription.started_at = started_at
        subscription.expires_at = _utc_from_timestamp(
            _sub_value(stripe_subscription, "current_period_end")
        )
    else:
        subscription.plan_id = free_plan.id
        subscription.status = "active"
        subscription.stripe_subscription_id = None
        subscription.cancelled_at = _utc_from_timestamp(
            _sub_value(stripe_subscription, "canceled_at")
        )
        subscription.expires_at = None

    db.commit()
    db.refresh(subscription)
    return subscription


def cancel_stripe_subscription(db: Session, user: User) -> bool:
    """Schedule cancellation in Stripe. Returns False if Stripe has nothing left to cancel."""
    subscription = get_user_subscription(db, user)
    if not subscription or not subscription.stripe_subscription_id:
        return False

    try:
        stripe.Subscription.modify(
            subscription.stripe_subscription_id,
            cancel_at_period_end=True,
        )
        return True
    except stripe.InvalidRequestError as exc:
        if exc.code != "resource_missing":
            raise

    # The stored ID is stale. Make sure the customer isn't being billed under another one.
    if not user.stripe_customer_id:
        return False

    billable = [
        item
        for item in stripe.Subscription.list(customer=user.stripe_customer_id).auto_paging_iter()
        if item.status in {"active", "trialing", "past_due", "unpaid"}
    ]
    for item in billable:
        stripe.Subscription.modify(item.id, cancel_at_period_end=True)
    if not billable:
        return False

    subscription.stripe_subscription_id = billable[0].id
    db.commit()
    return True


def sync_subscription_from_stripe(db: Session, user: User) -> Subscription:
    """Pull the latest subscription state from Stripe (fallback when webhooks are missed)."""
    if not is_stripe_configured():
        raise ValueError("Stripe is not configured")
    if not user.stripe_customer_id:
        return get_user_subscription(db, user) or ensure_user_subscription(db, user)

    stripe_subscriptions = stripe.Subscription.list(
        customer=user.stripe_customer_id,
        status="all",
        limit=10,
    )

    for stripe_subscription in stripe_subscriptions.data:
        if _sub_value(stripe_subscription, "status") in {"active", "trialing"}:
            return apply_stripe_subscription(db, user, stripe_subscription)

    subscription = get_user_subscription(db, user) or ensure_user_subscription(db, user)
    pro_plan = get_plan_by_slug(db, PLAN_PRO)
    free_plan = get_plan_by_slug(db, PLAN_FREE)
    if not free_plan:
        return subscription

    if pro_plan and subscription.plan_id == pro_plan.id and not subscription.stripe_subscription_id:
        subscription.plan_id = free_plan.id
        subscription.expires_at = None
        db.commit()
        db.refresh(subscription)

    return subscription


def handle_stripe_webhook(db: Session, payload: bytes, signature: str | None) -> None:
    if not STRIPE_WEBHOOK_SECRET:
        raise ValueError("Stripe webhook secret is not configured")

    event = stripe.Webhook.construct_event(payload, signature, STRIPE_WEBHOOK_SECRET)
    event_type = event["type"]
    data_object = event["data"]["object"]

    if event_type == "checkout.session.completed":
        _handle_checkout_completed(db, data_object)
        return

    if event_type in {"customer.subscription.updated", "customer.subscription.deleted"}:
        _handle_subscription_event(db, data_object)
        return


def _handle_checkout_completed(db: Session, session) -> None:
    if _sub_value(session, "mode") != "subscription":
        return

    metadata = _sub_value(session, "metadata") or {}
    user = _resolve_user(db, metadata, _sub_value(session, "customer"))
    if not user:
        return

    stripe_subscription_id = _sub_value(session, "subscription")
    if not stripe_subscription_id:
        return

    stripe_subscription = stripe.Subscription.retrieve(stripe_subscription_id)
    apply_stripe_subscription(db, user, stripe_subscription)


def _handle_subscription_event(db: Session, stripe_subscription) -> None:
    metadata = _sub_value(stripe_subscription, "metadata") or {}
    user = _resolve_user(
        db,
        metadata,
        _sub_value(stripe_subscription, "customer"),
    )
    if not user:
        return

    apply_stripe_subscription(db, user, stripe_subscription)


def _resolve_user(db: Session, metadata, customer_id: str | None) -> User | None:
    user_id = None
    if isinstance(metadata, dict):
        user_id = metadata.get("user_id")
    elif metadata is not None:
        user_id = _sub_value(metadata, "user_id")
    if user_id:
        user = db.query(User).filter(User.id == int(user_id)).first()
        if user:
            return user

    if customer_id:
        return db.query(User).filter(User.stripe_customer_id == customer_id).first()

    return None
