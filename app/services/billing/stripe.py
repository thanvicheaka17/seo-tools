import logging
from datetime import datetime, timezone

import stripe
from sqlalchemy.orm import Session

from app.core.config import (
    PLAN_FREE,
    PLAN_PRO,
    PUBLIC_APP_URL,
    STRIPE_ENABLED,
    STRIPE_PRO_PRICE_ID,
    STRIPE_SECRET_KEY,
    STRIPE_WEBHOOK_SECRET,
)
from app.models import Plan, Subscription, User
from app.repositories.billing import PlanRepository, SubscriptionRepository
from app.repositories.users import UserRepository
from app.services.billing.subscriptions import SubscriptionService

logger = logging.getLogger(__name__)

stripe.api_key = STRIPE_SECRET_KEY

CURRENCY = "usd"
ACTIVE_STATUSES = {"active", "trialing"}
BILLABLE_STATUSES = ACTIVE_STATUSES | {"past_due", "unpaid"}


def _utc_from_timestamp(value: int | None) -> datetime | None:
    if value is None:
        return None
    return datetime.fromtimestamp(value, tz=timezone.utc)


def _value(data, key: str):
    """Webhooks can deliver plain dicts, API calls return Stripe objects."""
    if isinstance(data, dict):
        return data.get(key)
    return getattr(data, key, None)


def _require_stripe() -> None:
    if not STRIPE_ENABLED:
        raise ValueError("Stripe is not configured")


class StripeService:
    """Payments. Raises ValueError for refused requests, StripeError if Stripe fails."""

    def __init__(self, db: Session):
        self.repository = SubscriptionRepository(db)
        self.plan_repository = PlanRepository(db)
        self.user_repository = UserRepository(db)
        self.subscription_service = SubscriptionService(db)

    def sync_prices(self) -> None:
        """Make checkout charge the Pro plan's own price, creating it in Stripe if needed.

        Stripe prices can't be edited, so a new amount needs a new price. Customers who
        already subscribed keep paying the old one.
        """
        if not STRIPE_ENABLED:
            return
        pro_plan = self.plan_repository.get_active(PLAN_PRO)
        if not pro_plan:
            return

        price = self._find_price(STRIPE_PRO_PRICE_ID or pro_plan.stripe_price_id)
        if STRIPE_PRO_PRICE_ID:
            if not price or not self._price_matches(price, pro_plan):
                logger.warning(
                    "STRIPE_PRO_PRICE_ID does not match the price shown for %s", pro_plan.name
                )
            pro_plan.stripe_price_id = STRIPE_PRO_PRICE_ID
        elif not price or not self._price_matches(price, pro_plan):
            product_id = price.product if price else self._create_product(pro_plan)
            pro_plan.stripe_price_id = self._create_price(pro_plan, product_id)
        self.plan_repository.save(pro_plan)

    def _find_price(self, price_id: str | None):
        if not price_id:
            return None
        try:
            return stripe.Price.retrieve(price_id)
        except stripe.InvalidRequestError as exc:
            if exc.code != "resource_missing":
                raise
            return None

    def _price_matches(self, price, plan: Plan) -> bool:
        return (
            price.active
            and price.unit_amount == plan.price_cents
            and price.currency == CURRENCY
            and price.recurring is not None
            and price.recurring.interval == plan.billing_interval
            and price.recurring.interval_count == 1
        )

    def _create_product(self, plan: Plan) -> str:
        product = stripe.Product.create(
            name=plan.name,
            description=plan.description or "Full access to every SEO tool",
            metadata={"plan_slug": plan.slug},
        )
        return product.id

    def _create_price(self, plan: Plan, product_id: str) -> str:
        price = stripe.Price.create(
            product=product_id,
            unit_amount=plan.price_cents,
            currency=CURRENCY,
            recurring={"interval": plan.billing_interval},
            metadata={"plan_slug": plan.slug},
        )
        return price.id

    def create_checkout(self, user: User, plan_slug: str) -> str:
        """URL of the Stripe page where the user pays."""
        _require_stripe()
        plan = self.plan_repository.get_active(plan_slug)
        if not plan or plan.slug == PLAN_FREE:
            raise ValueError("Invalid paid plan")
        if not plan.stripe_price_id:
            raise ValueError("Stripe price is not configured for this plan")

        metadata = {"user_id": str(user.id), "plan_slug": plan.slug}
        session = stripe.checkout.Session.create(
            customer=self._get_or_create_customer(user),
            mode="subscription",
            line_items=[{"price": plan.stripe_price_id, "quantity": 1}],
            success_url=f"{PUBLIC_APP_URL}/pricing?success=1",
            cancel_url=f"{PUBLIC_APP_URL}/pricing?cancelled=1",
            metadata=metadata,
            subscription_data={"metadata": metadata},
        )
        if not session.url:
            raise ValueError("Failed to create Stripe checkout session")
        return session.url

    def _get_or_create_customer(self, user: User) -> str:
        if not user.stripe_customer_id:
            customer = stripe.Customer.create(
                email=user.email,
                name=user.full_name or user.email,
                metadata={"user_id": str(user.id)},
            )
            user.stripe_customer_id = customer.id
            self.user_repository.save(user)
        return user.stripe_customer_id

    def create_portal(self, user: User) -> str:
        """URL of the Stripe page where the user manages their payments."""
        _require_stripe()
        if not user.stripe_customer_id:
            raise ValueError("No Stripe billing account found")

        session = stripe.billing_portal.Session.create(
            customer=user.stripe_customer_id,
            return_url=f"{PUBLIC_APP_URL}/pricing",
        )
        return session.url

    def cancel(self, user: User) -> Subscription:
        """Stop a paid plan at the end of its period, or go to Free at once."""
        subscription = self.repository.get_for_user(user.id)
        if subscription and subscription.stripe_subscription_id and STRIPE_ENABLED:
            if self._cancel_in_stripe(user, subscription):
                return subscription
            subscription.stripe_subscription_id = None
        return self.subscription_service.cancel(user)

    def _cancel_in_stripe(self, user: User, subscription: Subscription) -> bool:
        """Returns False if Stripe has nothing left to cancel."""
        try:
            stripe.Subscription.modify(
                subscription.stripe_subscription_id, cancel_at_period_end=True
            )
            return True
        except stripe.InvalidRequestError as exc:
            if exc.code != "resource_missing":
                raise

        # The stored ID is stale. Make sure the customer isn't being billed under another one.
        if not user.stripe_customer_id:
            return False

        customer_subscriptions = stripe.Subscription.list(customer=user.stripe_customer_id)
        billable = [
            item
            for item in customer_subscriptions.auto_paging_iter()
            if item.status in BILLABLE_STATUSES
        ]
        for item in billable:
            stripe.Subscription.modify(item.id, cancel_at_period_end=True)
        if not billable:
            return False

        subscription.stripe_subscription_id = billable[0].id
        self.repository.save(subscription)
        return True

    def sync(self, user: User) -> Subscription:
        """Pull the latest subscription state from Stripe (fallback when webhooks are missed)."""
        _require_stripe()
        if not user.stripe_customer_id:
            return self.subscription_service.ensure_subscription(user)

        stripe_subscriptions = stripe.Subscription.list(
            customer=user.stripe_customer_id,
            status="all",
            limit=10,
        )
        for stripe_subscription in stripe_subscriptions.data:
            if _value(stripe_subscription, "status") in ACTIVE_STATUSES:
                return self._apply(user, stripe_subscription)

        subscription = self.subscription_service.ensure_subscription(user)
        pro_plan = self.plan_repository.get_active(PLAN_PRO)
        free_plan = self.plan_repository.get_active(PLAN_FREE)
        on_pro = pro_plan and subscription.plan_id == pro_plan.id
        if free_plan and on_pro and not subscription.stripe_subscription_id:
            subscription.plan_id = free_plan.id
            subscription.expires_at = None
            self.repository.save(subscription)
        return subscription

    def _apply(self, user: User, stripe_subscription) -> Subscription:
        """Copy the state of a Stripe subscription to the user's own."""
        pro_plan = self.plan_repository.get_active(PLAN_PRO)
        free_plan = self.plan_repository.get_active(PLAN_FREE)
        if not pro_plan or not free_plan:
            raise ValueError("Plans are not configured")

        subscription = self.subscription_service.ensure_subscription(user)
        subscription.status = "active"
        if _value(stripe_subscription, "status") in ACTIVE_STATUSES:
            subscription.plan_id = pro_plan.id
            subscription.stripe_subscription_id = _value(stripe_subscription, "id")
            subscription.cancelled_at = None
            started_at = _utc_from_timestamp(_value(stripe_subscription, "start_date"))
            if started_at:
                subscription.started_at = started_at
            subscription.expires_at = _utc_from_timestamp(
                _value(stripe_subscription, "current_period_end")
            )
        else:
            subscription.plan_id = free_plan.id
            subscription.stripe_subscription_id = None
            subscription.cancelled_at = _utc_from_timestamp(
                _value(stripe_subscription, "canceled_at")
            )
            subscription.expires_at = None
        return self.repository.save(subscription)

    def handle_webhook(self, payload: bytes, signature: str | None) -> None:
        if not STRIPE_WEBHOOK_SECRET:
            raise ValueError("Stripe webhook secret is not configured")

        event = stripe.Webhook.construct_event(payload, signature, STRIPE_WEBHOOK_SECRET)
        data = event["data"]["object"]
        if event["type"] == "checkout.session.completed":
            self._on_checkout_completed(data)
        elif event["type"] in {"customer.subscription.updated", "customer.subscription.deleted"}:
            user = self._find_user(data)
            if user:
                self._apply(user, data)

    def _on_checkout_completed(self, session) -> None:
        if _value(session, "mode") != "subscription":
            return
        user = self._find_user(session)
        stripe_subscription_id = _value(session, "subscription")
        if user and stripe_subscription_id:
            self._apply(user, stripe.Subscription.retrieve(stripe_subscription_id))

    def _find_user(self, data) -> User | None:
        """By the user ID we put in the metadata, or else by Stripe customer."""
        user_id = _value(_value(data, "metadata") or {}, "user_id")
        user = self.user_repository.get(int(user_id)) if user_id else None
        if user:
            return user
        customer_id = _value(data, "customer")
        return self.user_repository.get_by_stripe_customer(customer_id) if customer_id else None
